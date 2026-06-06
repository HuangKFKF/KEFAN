import { configureStore } from '@reduxjs/toolkit';
import datasetReducer from './slices/datasetSlice';
import trainingReducer from './slices/trainingSlice';
import visualizationReducer from './slices/visualizationSlice';
import websocketReducer from './slices/websocketSlice';
import recommendationReducer from './slices/recommendationSlice';

export const store = configureStore({
  reducer: {
    dataset: datasetReducer,
    training: trainingReducer,
    visualization: visualizationReducer,
    websocket: websocketReducer,
    recommendation: recommendationReducer,
  },
  middleware: (getDefaultMiddleware) =>
    getDefaultMiddleware({
      serializableCheck: {
        ignoredActions: ['websocket/setConnection'],
        ignoredPaths: ['websocket.connection'],
      },
    }),
});

export type RootState = ReturnType<typeof store.getState>;
export type AppDispatch = typeof store.dispatch;