import { createSlice, PayloadAction } from '@reduxjs/toolkit';

interface WebSocketMessage {
  type: string;
  timestamp: string;
  [key: string]: any;
}

interface WebSocketState {
  connection: WebSocket | null;
  connected: boolean;
  messages: WebSocketMessage[];
  subscriptions: string[];
  error: string | null;
  reconnectAttempts: number;
  maxReconnectAttempts: number;
}

const initialState: WebSocketState = {
  connection: null,
  connected: false,
  messages: [],
  subscriptions: [],
  error: null,
  reconnectAttempts: 0,
  maxReconnectAttempts: 5,
};

const websocketSlice = createSlice({
  name: 'websocket',
  initialState,
  reducers: {
    setConnection: (state, action: PayloadAction<WebSocket | null>) => {
      state.connection = action.payload;
      state.connected = action.payload !== null;
      if (action.payload) {
        state.error = null;
        state.reconnectAttempts = 0;
      }
    },
    setConnected: (state, action: PayloadAction<boolean>) => {
      state.connected = action.payload;
    },
    addMessage: (state, action: PayloadAction<WebSocketMessage>) => {
      state.messages.push(action.payload);
      // Keep only the last 100 messages
      if (state.messages.length > 100) {
        state.messages = state.messages.slice(-100);
      }
    },
    addSubscription: (state, action: PayloadAction<string>) => {
      if (!state.subscriptions.includes(action.payload)) {
        state.subscriptions.push(action.payload);
      }
    },
    removeSubscription: (state, action: PayloadAction<string>) => {
      state.subscriptions = state.subscriptions.filter(
        sub => sub !== action.payload
      );
    },
    setError: (state, action: PayloadAction<string | null>) => {
      state.error = action.payload;
    },
    incrementReconnectAttempts: (state) => {
      state.reconnectAttempts += 1;
    },
    resetReconnectAttempts: (state) => {
      state.reconnectAttempts = 0;
    },
    clearMessages: (state) => {
      state.messages = [];
    },
  },
});

export const {
  setConnection,
  setConnected,
  addMessage,
  addSubscription,
  removeSubscription,
  setError,
  incrementReconnectAttempts,
  resetReconnectAttempts,
  clearMessages,
} = websocketSlice.actions;

export default websocketSlice.reducer;