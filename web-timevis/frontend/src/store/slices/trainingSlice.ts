import { createSlice, createAsyncThunk, PayloadAction } from '@reduxjs/toolkit';
import axios from '../../config/axios';

export interface TrainingTask {
  task_id: string;
  status: 'queued' | 'running' | 'completed' | 'failed' | 'cancelled';
  progress: number;
  current_epoch: number;
  total_epochs: number;
  mode: 'proxy' | 'active_learning';
  started_at?: string;
  completed_at?: string;
  error?: string;
  config: any;
}

export interface TrainingConfig {
  epochs: number;
  lambda1: number;
  lambda2: number;
  encoder_dims: number[];
  decoder_dims: number[];
  n_neighbors: number;
  max_epoch: number;
  patience: number;
}

interface TrainingState {
  tasks: TrainingTask[];
  currentTask: TrainingTask | null;
  loading: boolean;
  error: string | null;
  realTimeUpdates: { [taskId: string]: any };
}

const initialState: TrainingState = {
  tasks: [],
  currentTask: null,
  loading: false,
  error: null,
  realTimeUpdates: {},
};

// Async thunks
export const startTraining = createAsyncThunk(
  'training/startTraining',
  async (params: {
    dataset_path: string;
    training_mode: 'proxy' | 'active_learning';
    config?: TrainingConfig;
  }) => {
    const response = await axios.post('/api/v1/training/start', params);
    return response.data;
  }
);

export const fetchTrainingTasks = createAsyncThunk(
  'training/fetchTrainingTasks',
  async () => {
    // Add timestamp to prevent caching
    const response = await axios.get(`/api/v1/training/?_t=${Date.now()}`);
    console.log('[Training Tasks] Fetched:', response.data.tasks.length, 'tasks');
    // Log running tasks
    const runningTasks = response.data.tasks.filter((t: any) => t.status === 'running');
    runningTasks.forEach((task: any) => {
      console.log(`[Task ${task.task_id.slice(0, 8)}] Progress: ${task.progress}%, Status: ${task.status}`);
    });
    return response.data.tasks;
  }
);

export const fetchTrainingStatus = createAsyncThunk(
  'training/fetchTrainingStatus',
  async (taskId: string) => {
    // Add timestamp to prevent caching
    const response = await axios.get(`/api/v1/training/${taskId}?_t=${Date.now()}`);
    return response.data;
  }
);

export const cancelTraining = createAsyncThunk(
  'training/cancelTraining',
  async (taskId: string) => {
    await axios.delete(`/api/v1/training/${taskId}`);
    return taskId;
  }
);

export const fetchTrainingResults = createAsyncThunk(
  'training/fetchTrainingResults',
  async (taskId: string) => {
    const response = await axios.get(`/api/v1/training/${taskId}/results`);
    return { taskId, results: response.data };
  }
);

const trainingSlice = createSlice({
  name: 'training',
  initialState,
  reducers: {
    setCurrentTask: (state, action: PayloadAction<TrainingTask | null>) => {
      state.currentTask = action.payload;
    },
    updateTaskProgress: (state, action: PayloadAction<{
      taskId: string;
      progress: number;
      current_epoch: number;
      status?: 'queued' | 'running' | 'completed' | 'failed' | 'cancelled';
      [key: string]: any;
    }>) => {
      const { taskId, ...updateData } = action.payload;
      
      // Update in tasks array
      const taskIndex = state.tasks.findIndex(task => task.task_id === taskId);
      if (taskIndex !== -1) {
        state.tasks[taskIndex] = { ...state.tasks[taskIndex], ...updateData };
      }
      
      // Update current task if it matches
      if (state.currentTask && state.currentTask.task_id === taskId) {
        state.currentTask = { ...state.currentTask, ...updateData };
      }
      
      // Store real-time update
      state.realTimeUpdates[taskId] = {
        ...state.realTimeUpdates[taskId],
        ...updateData,
        timestamp: new Date().toISOString(),
      };
    },
    clearError: (state) => {
      state.error = null;
    },
    clearRealTimeUpdates: (state, action: PayloadAction<string>) => {
      delete state.realTimeUpdates[action.payload];
    },
  },
  extraReducers: (builder) => {
    builder
      // Start training
      .addCase(startTraining.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(startTraining.fulfilled, (state, action) => {
        state.loading = false;
        // The task will be added when we fetch the task list
      })
      .addCase(startTraining.rejected, (state, action) => {
        state.loading = false;
        state.error = action.error.message || 'Failed to start training';
      })
      // Fetch training tasks
      .addCase(fetchTrainingTasks.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(fetchTrainingTasks.fulfilled, (state, action) => {
        state.loading = false;
        console.log('[Redux] Updating tasks, count:', action.payload.length);
        state.tasks = action.payload;
        // Log running tasks in store
        const runningTasks = state.tasks.filter(t => t.status === 'running');
        console.log('[Redux] Running tasks in store:', runningTasks.length);
        runningTasks.forEach(task => {
          console.log(`[Redux Store] Task ${task.task_id.slice(0, 8)}: ${task.progress}%`);
        });
      })
      .addCase(fetchTrainingTasks.rejected, (state, action) => {
        state.loading = false;
        state.error = action.error.message || 'Failed to fetch training tasks';
      })
      // Fetch training status
      .addCase(fetchTrainingStatus.fulfilled, (state, action) => {
        const task = action.payload;
        const taskIndex = state.tasks.findIndex(t => t.task_id === task.task_id);
        if (taskIndex !== -1) {
          state.tasks[taskIndex] = task;
        }
        if (state.currentTask && state.currentTask.task_id === task.task_id) {
          state.currentTask = task;
        }
      })
      // Cancel training
      .addCase(cancelTraining.fulfilled, (state, action) => {
        const taskId = action.payload;
        const taskIndex = state.tasks.findIndex(t => t.task_id === taskId);
        if (taskIndex !== -1) {
          state.tasks[taskIndex].status = 'cancelled';
        }
        if (state.currentTask && state.currentTask.task_id === taskId) {
          state.currentTask.status = 'cancelled';
        }
      });
  },
});

export const {
  setCurrentTask,
  updateTaskProgress,
  clearError,
  clearRealTimeUpdates,
} = trainingSlice.actions;

export default trainingSlice.reducer;