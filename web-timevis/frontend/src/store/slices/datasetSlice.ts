import { createSlice, createAsyncThunk, PayloadAction } from '@reduxjs/toolkit';
import axios from '../../config/axios';

export interface Dataset {
  name?: string;  // New format from backend
  filename?: string;  // Old format for backward compatibility
  path?: string;  // Full path to dataset
  task_type?: string;  // Task type: classification, detection, etc.
  epochs?: number;  // Number of epochs available
  visualizable?: boolean;
  visualization_reason?: string;
  available_epochs?: number[];
  size: number;
  modified: number;
}

interface DatasetState {
  datasets: Dataset[];
  loading: boolean;
  error: string | null;
  uploading: boolean;
  uploadProgress: number;
}

const initialState: DatasetState = {
  datasets: [],
  loading: false,
  error: null,
  uploading: false,
  uploadProgress: 0,
};

// Async thunks
export const fetchDatasets = createAsyncThunk(
  'dataset/fetchDatasets',
  async () => {
    const response = await axios.get('/api/v1/datasets/list');
    return response.data.datasets;
  }
);

export const uploadDataset = createAsyncThunk(
  'dataset/uploadDataset',
  async (file: File, { dispatch }) => {
    const formData = new FormData();
    formData.append('file', file);

    const response = await axios.post('/api/v1/datasets/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
      onUploadProgress: (progressEvent) => {
        if (progressEvent.total) {
          const progress = Math.round((progressEvent.loaded * 100) / progressEvent.total);
          dispatch(setUploadProgress(progress));
        }
      },
    });

    return response.data;
  }
);

export const deleteDataset = createAsyncThunk(
  'dataset/deleteDataset',
  async (filename: string) => {
    await axios.delete(`/api/v1/datasets/${filename}`);
    return filename;
  }
);

const datasetSlice = createSlice({
  name: 'dataset',
  initialState,
  reducers: {
    setUploadProgress: (state, action: PayloadAction<number>) => {
      state.uploadProgress = action.payload;
    },
    clearError: (state) => {
      state.error = null;
    },
  },
  extraReducers: (builder) => {
    builder
      // Fetch datasets
      .addCase(fetchDatasets.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(fetchDatasets.fulfilled, (state, action) => {
        state.loading = false;
        state.datasets = action.payload;
      })
      .addCase(fetchDatasets.rejected, (state, action) => {
        state.loading = false;
        state.error = action.error.message || 'Failed to fetch datasets';
      })
      // Upload dataset
      .addCase(uploadDataset.pending, (state) => {
        state.uploading = true;
        state.uploadProgress = 0;
        state.error = null;
      })
      .addCase(uploadDataset.fulfilled, (state) => {
        state.uploading = false;
        state.uploadProgress = 100;
      })
      .addCase(uploadDataset.rejected, (state, action) => {
        state.uploading = false;
        state.uploadProgress = 0;
        state.error = action.error.message || 'Failed to upload dataset';
      })
      // Delete dataset
      .addCase(deleteDataset.fulfilled, (state, action) => {
        state.datasets = state.datasets.filter(
          (dataset) => dataset.filename !== action.payload
        );
      })
      .addCase(deleteDataset.rejected, (state, action) => {
        state.error = action.error.message || 'Failed to delete dataset';
      });
  },
});

export const { setUploadProgress, clearError } = datasetSlice.actions;
export default datasetSlice.reducer;
