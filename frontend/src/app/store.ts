import { configureStore } from '@reduxjs/toolkit';
import authReducer from '../features/authSlice';
import { apiSlice } from '../api/apiSlice';

// A factory so tests can build an isolated store per test.
export const createStore = () =>
  configureStore({
    reducer: {
      auth: authReducer,
      [apiSlice.reducerPath]: apiSlice.reducer,
    },
    middleware: (getDefaultMiddleware) =>
      getDefaultMiddleware().concat(apiSlice.middleware),
  });

export const store = createStore();

export type AppStore = ReturnType<typeof createStore>;
export type RootState = ReturnType<AppStore['getState']>;
export type AppDispatch = AppStore['dispatch'];
