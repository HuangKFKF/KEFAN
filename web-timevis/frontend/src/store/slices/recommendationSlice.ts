/**
 * Redux slice for recommendation and anomaly detection
 */
import { createSlice, createAsyncThunk, PayloadAction } from '@reduxjs/toolkit';
import { RootState } from '../store';
import axios from '../../config/axios';
import {
  notifyRecommendationSuccess,
  notifyFeedbackSuccess,
  notifyAnomalySuccess,
  notifyAPIError
} from '../../utils/notification';

// ============================================================================
// Types
// ============================================================================

export interface RecommendationState {
  // Strategy and parameters
  strategy: 'interest_potential' | 'random' | 'uncertainty';
  budget: number;
  
  // Recommended samples
  suggestedIndices: number[];
  scores: number[];
  labels: Array<number | string>;
  predictions: Array<number | string>;
  confidences: number[];
  sessionId: string | null;
  
  // User feedback
  acceptedIndices: number[];
  rejectedIndices: number[];
  feedbackMap: Record<number, 'accept' | 'reject' | 'pending'>;
  
  // Anomaly detection
  anomalyStrategy: 'tb_sampling' | 'feedback';
  anomalyIndices: number[];
  cleanIndices: number[];
  anomalyScores: number[];
  
  // UI state
  loading: boolean;
  error: string | null;
  lastUpdated: number | null;
  
  // Metadata
  metadata: {
    strategy?: string;
    total_samples?: number;
    computation_time?: number;
    task_type?: 'classification' | 'detection';
    classes?: string[];
  };
  
  // Detection-specific fields
  image_ids?: number[];
  bounding_boxes?: number[][];
  matched_ious?: number[];
  detection_status?: number[];
}

export interface SuggestRequest {
  task_id: string;
  epoch: number;
  strategy: string;
  budget: number;
  accepted_indices?: number[];
  rejected_indices?: number[];
}

export interface SuggestResponse {
  suggested_indices: number[];
  scores: number[];
  labels: Array<number | string>;
  predictions: Array<number | string>;
  confidences: number[];
  metadata: {
    strategy: string;
    total_samples: number;
    computation_time: number;
    task_type?: 'classification' | 'detection';
    classes?: string[];
  };
  session_id: string;
  image_ids?: number[];
  bounding_boxes?: number[][];
  matched_ious?: number[];
  detection_status?: number[];
}

export interface FeedbackRequest {
  task_id: string;
  epoch: number;
  accepted_indices: number[];
  rejected_indices: number[];
  session_id?: string;
}

export interface AnomalyDetectRequest {
  task_id: string;
  epoch: number;
  strategy: string;
  budget: number;
  accepted_indices?: number[];
  rejected_indices?: number[];
}

export interface AnomalyDetectResponse {
  anomaly_indices: number[];
  clean_indices: number[];
  scores: number[];
  labels: number[];
  metadata: {
    strategy: string;
    total_anomalies: number;
    computation_time: number;
  };
}

// ============================================================================
// Initial State
// ============================================================================

const initialState: RecommendationState = {
  strategy: 'interest_potential',
  budget: 10,
  
  suggestedIndices: [],
  scores: [],
  labels: [],
  predictions: [],
  confidences: [],
  sessionId: null,
  
  acceptedIndices: [],
  rejectedIndices: [],
  feedbackMap: {},
  
  anomalyStrategy: 'tb_sampling',
  anomalyIndices: [],
  cleanIndices: [],
  anomalyScores: [],
  
  loading: false,
  error: null,
  lastUpdated: null,
  
  metadata: {},
  image_ids: [],
  bounding_boxes: [],
  matched_ious: [],
  detection_status: [],
};

// ============================================================================
// Async Thunks
// ============================================================================

/**
 * Fetch recommendations from API
 */
export const fetchRecommendations = createAsyncThunk(
  'recommendation/fetchRecommendations',
  async (request: SuggestRequest, { rejectWithValue }) => {
    try {
      const response = await axios.post('/api/v1/recommendation/suggest', request);
      return response.data as SuggestResponse;
    } catch (error: any) {
      const message = error.response?.data?.detail || error.message || 'Failed to fetch recommendations';
      return rejectWithValue(message);
    }
  }
);

/**
 * Submit user feedback to API
 */
export const submitFeedback = createAsyncThunk(
  'recommendation/submitFeedback',
  async (request: FeedbackRequest, { rejectWithValue }) => {
    try {
      const response = await axios.post('/api/v1/recommendation/feedback', request);
      return response.data;
    } catch (error: any) {
      const message = error.response?.data?.detail || error.message || 'Failed to submit feedback';
      return rejectWithValue(message);
    }
  }
);

/**
 * Detect anomalies from API
 */
export const detectAnomalies = createAsyncThunk(
  'recommendation/detectAnomalies',
  async (request: AnomalyDetectRequest, { rejectWithValue }) => {
    try {
      const response = await axios.post('/api/v1/recommendation/anomaly/detect', request);
      return response.data as AnomalyDetectResponse;
    } catch (error: any) {
      const message = error.response?.data?.detail || error.message || 'Failed to detect anomalies';
      return rejectWithValue(message);
    }
  }
);

// ============================================================================
// Slice
// ============================================================================

const recommendationSlice = createSlice({
  name: 'recommendation',
  initialState,
  reducers: {
    // Set strategy
    setStrategy: (state, action: PayloadAction<'interest_potential' | 'random' | 'uncertainty'>) => {
      state.strategy = action.payload;
    },
    
    // Set budget
    setBudget: (state, action: PayloadAction<number>) => {
      state.budget = action.payload;
    },
    
    // Set anomaly strategy
    setAnomalyStrategy: (state, action: PayloadAction<'tb_sampling' | 'feedback'>) => {
      state.anomalyStrategy = action.payload;
    },
    
    // Add feedback for a single sample
    addFeedback: (state, action: PayloadAction<{ index: number; type: 'accept' | 'reject' }>) => {
      const { index, type } = action.payload;
      
      // Remove from opposite list if exists
      if (type === 'accept') {
        state.rejectedIndices = state.rejectedIndices.filter(i => i !== index);
        if (!state.acceptedIndices.includes(index)) {
          state.acceptedIndices.push(index);
        }
      } else {
        state.acceptedIndices = state.acceptedIndices.filter(i => i !== index);
        if (!state.rejectedIndices.includes(index)) {
          state.rejectedIndices.push(index);
        }
      }
      
      // Update feedback map
      state.feedbackMap[index] = type;
    },
    
    // Add batch feedback
    addBatchFeedback: (state, action: PayloadAction<{ indices: number[]; type: 'accept' | 'reject' }>) => {
      const { indices, type } = action.payload;
      
      indices.forEach(index => {
        if (type === 'accept') {
          state.rejectedIndices = state.rejectedIndices.filter(i => i !== index);
          if (!state.acceptedIndices.includes(index)) {
            state.acceptedIndices.push(index);
          }
        } else {
          state.acceptedIndices = state.acceptedIndices.filter(i => i !== index);
          if (!state.rejectedIndices.includes(index)) {
            state.rejectedIndices.push(index);
          }
        }
        
        state.feedbackMap[index] = type;
      });
    },
    
    // Clear all feedback
    clearFeedback: (state) => {
      state.acceptedIndices = [];
      state.rejectedIndices = [];
      state.feedbackMap = {};
    },
    
    // Clear recommendations
    clearRecommendations: (state) => {
      state.suggestedIndices = [];
      state.scores = [];
      state.labels = [];
      state.predictions = [];
      state.confidences = [];
      state.sessionId = null;
      state.metadata = {};
      state.image_ids = [];
      state.bounding_boxes = [];
      state.matched_ious = [];
      state.detection_status = [];
    },
    
    // Clear anomalies
    clearAnomalies: (state) => {
      state.anomalyIndices = [];
      state.cleanIndices = [];
      state.anomalyScores = [];
    },
    
    // Clear error
    clearError: (state) => {
      state.error = null;
    },
  },
  extraReducers: (builder) => {
    // Fetch recommendations
    builder
      .addCase(fetchRecommendations.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(fetchRecommendations.fulfilled, (state, action) => {
        state.loading = false;
        state.suggestedIndices = action.payload.suggested_indices;
        state.scores = action.payload.scores;
        state.labels = action.payload.labels;
        state.predictions = action.payload.predictions;
        state.confidences = action.payload.confidences;
        state.sessionId = action.payload.session_id;
        state.metadata = action.payload.metadata;
        state.image_ids = action.payload.image_ids || [];
        state.bounding_boxes = action.payload.bounding_boxes || [];
        state.matched_ious = action.payload.matched_ious || [];
        state.detection_status = action.payload.detection_status || [];
        state.lastUpdated = Date.now();
        
        // Initialize feedback map for new samples
        action.payload.suggested_indices.forEach(index => {
          if (!state.feedbackMap[index]) {
            state.feedbackMap[index] = 'pending';
          }
        });
        
        // Show success notification
        notifyRecommendationSuccess(
          action.payload.suggested_indices.length,
          action.payload.metadata.strategy
        );
      })
      .addCase(fetchRecommendations.rejected, (state, action) => {
        state.loading = false;
        state.error = action.payload as string;
        
        // Show error notification
        notifyAPIError({ message: action.payload });
      });
    
    // Submit feedback
    builder
      .addCase(submitFeedback.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(submitFeedback.fulfilled, (state, action) => {
        state.loading = false;
        
        // Show success notification
        const acceptedCount = state.acceptedIndices.length;
        const rejectedCount = state.rejectedIndices.length;
        notifyFeedbackSuccess(acceptedCount, rejectedCount);
      })
      .addCase(submitFeedback.rejected, (state, action) => {
        state.loading = false;
        state.error = action.payload as string;
        
        // Show error notification
        notifyAPIError({ message: action.payload });
      });
    
    // Detect anomalies
    builder
      .addCase(detectAnomalies.pending, (state) => {
        state.loading = true;
        state.error = null;
      })
      .addCase(detectAnomalies.fulfilled, (state, action) => {
        state.loading = false;
        state.anomalyIndices = action.payload.anomaly_indices;
        state.cleanIndices = action.payload.clean_indices;
        state.anomalyScores = action.payload.scores;
        state.metadata = action.payload.metadata;
        state.lastUpdated = Date.now();
        
        // Show success notification
        notifyAnomalySuccess(
          action.payload.anomaly_indices.length,
          action.payload.clean_indices.length
        );
      })
      .addCase(detectAnomalies.rejected, (state, action) => {
        state.loading = false;
        state.error = action.payload as string;
        
        // Show error notification
        notifyAPIError({ message: action.payload });
      });
  },
});

// ============================================================================
// Actions
// ============================================================================

export const {
  setStrategy,
  setBudget,
  setAnomalyStrategy,
  addFeedback,
  addBatchFeedback,
  clearFeedback,
  clearRecommendations,
  clearAnomalies,
  clearError,
} = recommendationSlice.actions;

// ============================================================================
// Selectors
// ============================================================================

export const selectRecommendation = (state: RootState) => state.recommendation;
export const selectStrategy = (state: RootState) => state.recommendation.strategy;
export const selectBudget = (state: RootState) => state.recommendation.budget;
export const selectSuggestedIndices = (state: RootState) => state.recommendation.suggestedIndices;
export const selectAcceptedIndices = (state: RootState) => state.recommendation.acceptedIndices;
export const selectRejectedIndices = (state: RootState) => state.recommendation.rejectedIndices;
export const selectFeedbackMap = (state: RootState) => state.recommendation.feedbackMap;
export const selectAnomalyIndices = (state: RootState) => state.recommendation.anomalyIndices;
export const selectCleanIndices = (state: RootState) => state.recommendation.cleanIndices;
export const selectLoading = (state: RootState) => state.recommendation.loading;
export const selectError = (state: RootState) => state.recommendation.error;

// ============================================================================
// Export
// ============================================================================

export default recommendationSlice.reducer;
