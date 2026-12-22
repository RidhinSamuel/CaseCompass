import {
  createApi,
  fetchBaseQuery,
  type BaseQueryFn,
  type FetchArgs,
  type FetchBaseQueryError,
} from '@reduxjs/toolkit/query/react';
import type { RootState } from '../app/store';
import { logout, type User } from '../features/authSlice';

// Which pages of an uploaded PDF were read (page numbers are 1-based).
export interface ExtractionReport {
  page_count: number;
  text_page_count: number;
  scanned_pages: number[];
  blank_pages: number[];
  pages_with_unread_images: number[];
}

export interface Document {
  id: string;
  user_id: string;
  case_id?: string | null;
  title: string;
  source_filename?: string | null;
  status: string;
  chunk_count: number;
  created_at: string;
  extraction?: ExtractionReport | null;
  // Short fixed sentence, set only when status is "failed".
  failure_reason?: string | null;
  // CC-034: how the document arrived and its free-label tags (copied onto its chunks).
  source?: 'upload' | 'paste';
  tags?: string[];
}

// A case is derived from `case_id`: the caller's documents that share it.
export interface CaseSummary {
  case_id: string;
  document_count: number;
  chunk_count: number;
  // Documents per status; only statuses that occur are present.
  status_counts: Record<string, number>;
  last_activity: string;
}

export interface CaseDetail extends CaseSummary {
  documents: Document[];
}

// Non-secret configuration shown on the Settings page.
export interface SystemInfo {
  embedding_model: string;
  embedding_dim: number;
  llm_model: string;
  rerank_model: string;
}

export interface SearchHit {
  chunk_id: string;
  document_id: string;
  document_title: string;
  content: string;
  score: number;
  vector_rank?: number | null;
  bm25_rank?: number | null;
  rerank_score?: number | null;
  case_id?: string | null;
  chunk_index: number;
  source?: 'upload' | 'paste' | null;
  tags?: string[];
}

export interface SearchResponse {
  query: string;
  answer: string;
  hits: SearchHit[];
}

// The login body repeats the access token for API clients; the web app ignores it
// and relies on the httpOnly cookie.
export interface TokenResponse {
  access_token: string;
  token_type: string;
}

export interface RegisterRequest {
  email: string;
  password: string;
  full_name?: string;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface CreateDocumentRequest {
  title: string;
  raw_text: string;
  case_id?: string;
  metadata?: Record<string, unknown>;
  tags?: string[];
}

export interface SearchRequest {
  query: string;
  case_id?: string;
  top_k?: number;
  // Optional filters: only chunks with ANY of these tags, and/or from this source.
  tags?: string[];
  source?: 'upload' | 'paste';
}

// API base URL: same-origin "/api" by default (nginx / Vite proxy forward it).
// Set VITE_API_BASE_URL at build time when the API lives on another domain.
// `||` (not `??`): the Docker build passes an empty string when the arg is unset.
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api';

// `credentials: 'include'` sends the httpOnly session cookies on every call. There is
// no Authorization header: the token is never visible to JavaScript.
const rawBaseQuery = fetchBaseQuery({
  baseUrl: API_BASE_URL,
  credentials: 'include',
});

// Auth endpoints that must never trigger a refresh-and-retry (a wrong password is
// a plain 401, and refresh/logout failing must not loop).
const NO_REFRESH_URLS = ['/auth/login', '/auth/register', '/auth/refresh', '/auth/logout'];
const urlOf = (args: string | FetchArgs) => (typeof args === 'string' ? args : args.url);

// One refresh at a time: parallel 401s share the same attempt (the refresh token
// is single use, so two concurrent refreshes would fail one of them).
let refreshing: Promise<boolean> | null = null;
const refreshSession = (
  api: Parameters<typeof rawBaseQuery>[1],
  extraOptions: Parameters<typeof rawBaseQuery>[2],
): Promise<boolean> => {
  if (!refreshing) {
    refreshing = Promise.resolve(
      rawBaseQuery({ url: '/auth/refresh', method: 'POST' }, api, extraOptions),
    )
      .then((r) => !r.error)
      .finally(() => {
        refreshing = null;
      });
  }
  return refreshing;
};

// On a 401: try to refresh the session once and repeat the request; if that fails,
// log the user out (and drop cached data) instead of leaving them on a page where
// every request fails.
const baseQueryWithAuth: BaseQueryFn<string | FetchArgs, unknown, FetchBaseQueryError> = async (
  args,
  api,
  extraOptions,
) => {
  let result = await rawBaseQuery(args, api, extraOptions);
  if (result.error?.status === 401 && !NO_REFRESH_URLS.includes(urlOf(args))) {
    if (await refreshSession(api, extraOptions)) {
      result = await rawBaseQuery(args, api, extraOptions);
    }
    if (result.error?.status === 401) {
      const wasSignedIn = (api.getState() as RootState).auth.isAuthenticated;
      api.dispatch(logout());
      // Only when a signed-in session just ended: an anonymous visitor's failed
      // /auth/me must not reset the cache, or the refetch would loop. Deferred
      // because resetting from inside a running query would cancel it.
      if (wasSignedIn) {
        setTimeout(() => api.dispatch(apiSlice.util.resetApiState()), 0);
      }
    }
  }
  return result;
};

export const apiSlice = createApi({
  reducerPath: 'api',
  baseQuery: baseQueryWithAuth,
  tagTypes: ['Document', 'User', 'Case'],
  endpoints: (builder) => ({
    registerUser: builder.mutation<User, RegisterRequest>({
      query: (userData) => ({
        url: '/auth/register',
        method: 'POST',
        body: userData,
      }),
    }),
    loginUser: builder.mutation<TokenResponse, LoginRequest>({
      query: (credentials) => {
        const formData = new URLSearchParams();
        formData.append('username', credentials.email);
        formData.append('password', credentials.password);
        return {
          url: '/auth/login',
          method: 'POST',
          body: formData,
          headers: {
            'Content-Type': 'application/x-www-form-urlencoded',
          },
        };
      },
      // Only after a successful login (a wrong password must not refetch /auth/me).
      invalidatesTags: (_result, error) => (error ? [] : ['User']),
    }),
    logoutUser: builder.mutation<void, void>({
      query: () => ({ url: '/auth/logout', method: 'POST' }),
    }),
    getMe: builder.query<User, void>({
      query: () => '/auth/me',
      // Function form so a failed (401) result is also tagged and refetches after login.
      providesTags: () => ['User'],
    }),
    getDocuments: builder.query<Document[], void>({
      query: () => '/documents',
      providesTags: ['Document'],
    }),
    getCases: builder.query<CaseSummary[], void>({
      query: () => '/cases',
      providesTags: ['Case'],
    }),
    getCase: builder.query<CaseDetail, string>({
      // The id is free text: encode it so `/`, `?`, `#` and `%` stay inside one path segment.
      query: (caseId) => `/cases/${encodeURIComponent(caseId)}`,
      providesTags: ['Case'],
    }),
    getSystemInfo: builder.query<SystemInfo, void>({
      query: () => '/system/info',
    }),
    createDocument: builder.mutation<Document, CreateDocumentRequest>({
      query: (docData) => ({
        url: '/documents',
        method: 'POST',
        body: docData,
      }),
      invalidatesTags: ['Document', 'Case'],
    }),
    uploadDocument: builder.mutation<Document, FormData>({
      // No Content-Type header: the browser adds the multipart boundary.
      query: (formData) => ({
        url: '/documents/upload',
        method: 'POST',
        body: formData,
      }),
      invalidatesTags: ['Document', 'Case'],
    }),
    deleteDocument: builder.mutation<void, string>({
      query: (id) => ({ url: `/documents/${id}`, method: 'DELETE' }),
      invalidatesTags: ['Document', 'Case'],
    }),
    retryDocument: builder.mutation<Document, string>({
      query: (id) => ({ url: `/documents/${id}/retry`, method: 'POST' }),
      invalidatesTags: ['Document', 'Case'],
    }),
    searchCases: builder.mutation<SearchResponse, SearchRequest>({
      query: (searchParams) => ({
        url: '/search',
        method: 'POST',
        body: searchParams,
      }),
    }),
  }),
});

export const {
  useRegisterUserMutation,
  useLoginUserMutation,
  useLogoutUserMutation,
  useGetMeQuery,
  useGetDocumentsQuery,
  useGetCasesQuery,
  useGetCaseQuery,
  useGetSystemInfoQuery,
  useCreateDocumentMutation,
  useUploadDocumentMutation,
  useDeleteDocumentMutation,
  useRetryDocumentMutation,
  useSearchCasesMutation,
} = apiSlice;
