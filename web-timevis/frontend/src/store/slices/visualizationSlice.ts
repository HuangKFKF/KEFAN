import { createSlice, createAsyncThunk, PayloadAction } from '@reduxjs/toolkit';
import axios from '../../config/axios';

export interface EmbeddingData {
  task_id: string;
  epoch: number;
  embedding: number[][];
  labels: number[];
  metadata: {
    n_points: number;
    n_classes: number;
    algorithm: string;
  };
}

export interface AnimationFrame {
  epoch: number;
  embedding: number[][];
  timestamp: string;
}

export interface AnimationData {
  task_id: string;
  animation_frames: AnimationFrame[];
  metadata: {
    total_epochs: number;
    n_points: number;
  };
}

export interface TrainingMetrics {
  task_id: string;
  metrics: {
    epochs: number[];
    train_loss: number[];
    val_loss: number[];
    train_accuracy: number[];
    val_accuracy: number[];
  };
  summary: {
    best_epoch: number;
    best_val_loss: number;
    final_train_acc: number;
    final_val_acc: number;
  };
}

interface VisualizationState {
  embeddingData: { [taskId: string]: EmbeddingData };
  animationData: { [taskId: string]: AnimationData };
  metricsData: { [taskId: string]: TrainingMetrics };
  loading: boolean;
  error: string | null;
  currentTaskId: string | null;
  currentEpoch: number;
  isPlaying: boolean;
  playbackSpeed: number;
}

const initialState: VisualizationState = {
  embeddingData: {},
  animationData: {},
  metricsData: {},
  loading: false,
  error: null,
  currentTaskId: null,
  currentEpoch: 1,
  isPlaying: false,
  playbackSpeed: 1000, // ms per frame
};

// Async thunks
export const fetchEmbeddingData = createAsyncThunk(
  'visualization/fetchEmbeddingData',
  async (params: { taskId: string; epoch?: number }) => {
    const { taskId, epoch } = params;
    const url = epoch 
      ? `/api/v1/visualization/${taskId}/embedding?epoch=${epoch}`
      : `/api/v1/visualization/${taskId}/embedding`;
    const response = await axios.get(url);
    return response.data;
  }
);

export const fetchAnimationData = createAsyncThunk(
  'visualization/fetchAnimationData',
  async (taskId: string) => {
    const response = await axios.get(`/api/v1/visualization/${taskId}/animation`);
    return response.data;
  }
);

export const fetchTrainingMetrics = createAsyncThunk(
  'visualization/fetchTrainingMetrics',
  async (taskId: string) => {
    const response = await axios.get(`/api/v1/visualization/${taskId}/metrics`);
    return response.data;
  }
);

const visualizationSlice = createSlice({
  name: 'visualization',
  initialState,
  reducers: {
    setCurrentTaskId: (state, action: PayloadAction<string | null>) => {
      state.currentTaskId = action.payload;
      state.currentEpoch = 1;
      state.isPlaying = false;
    },
    setCurrentEpoch: (state, action: PayloadAction<number>) => {
      state.currentEpoch = action.payload;
    },
    setIsPlaying: (state, action: PayloadAction<boolean>) => {
      state.isPlaying = action.payload;
    },
    setPlaybackSpeed: (state, action: PayloadAction<number>) => {
      state.playbackSpeed = action.payload;
    },
    nextEpoch: (state) => {
      if (state.currentTaskId && state.animationData[state.currentTaskId]) {
        const maxEpoch = state.animationData[state.currentTaskId].animation_frames.length;
        if (state.currentEpoch < maxEpoch) {
          state.currentEpoch += 1;
        } else {
          state.isPlaying = false; // Stop at the end
        }
      }
    },
    previousEpoch: (state) => {
      if (state.currentEpoch > 1) {
        state.currentEpoch -= 1;
      }
    },
    clearError: (state) => {
      state.error = null;
    },
  },
  extraReducers: (builder) => {
    builder
      // Fetch embedding data
      .addCase(fetchEmbeddingData.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(fetchEmbeddingData.fulfilled, (state, action) => {
        state.loading = false;
        const data = action.payload;
        state.embeddingData[data.task_id] = data;
      })
      .addCase(fetchEmbeddingData.rejected, (state, action) => {
        state.loading = false;
        state.error = action.error.message || 'Failed to fetch embedding data';
      })
      // Fetch animation data
      .addCase(fetchAnimationData.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(fetchAnimationData.fulfilled, (state, action) => {
        state.loading = false;
        const data = action.payload;
        state.animationData[data.task_id] = data;
      })
      .addCase(fetchAnimationData.rejected, (state, action) => {
        state.loading = false;
        state.error = action.error.message || 'Failed to fetch animation data';
      })
      // Fetch training metrics
      .addCase(fetchTrainingMetrics.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(fetchTrainingMetrics.fulfilled, (state, action) => {
        state.loading = false;
        const data = action.payload;
        state.metricsData[data.task_id] = data;
      })
      .addCase(fetchTrainingMetrics.rejected, (state, action) => {
        state.loading = false;
        state.error = action.error.message || 'Failed to fetch training metrics';
      });
  },
});

export const {
  setCurrentTaskId,
  setCurrentEpoch,
  setIsPlaying,
  setPlaybackSpeed,
  nextEpoch,
  previousEpoch,
  clearError,
} = visualizationSlice.actions;

export default visualizationSlice.reducer;