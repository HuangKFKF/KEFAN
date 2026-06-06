/**
 * API client for recommendation and anomaly detection
 */

// ============================================================================
// Types
// ============================================================================

export interface SuggestRequest {
  task_id: string;
  epoch: number;
  strategy: 'interest_potential' | 'random' | 'uncertainty';
  budget: number;
  accepted_indices?: number[];
  rejected_indices?: number[];
}

export interface SuggestResponse {
  suggested_indices: number[];
  scores: number[];
  labels: number[];
  predictions: number[];
  confidences: number[];
  metadata: {
    strategy: string;
    total_samples: number;
    computation_time: number;
  };
  session_id: string;
}

export interface FeedbackRequest {
  task_id: string;
  epoch: number;
  accepted_indices: number[];
  rejected_indices: number[];
  session_id?: string;
}

export interface FeedbackResponse {
  status: string;
  message: string;
  feedback_count: {
    accepted: number;
    rejected: number;
    total: number;
  };
}

export interface AnomalyDetectRequest {
  task_id: string;
  epoch: number;
  strategy: 'tb_sampling' | 'feedback';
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

export interface APIError {
  message: string;
  status: number;
  detail?: string;
}

// ============================================================================
// API Client Class
// ============================================================================

class RecommendationAPI {
  private baseURL: string;

  constructor(baseURL: string = '/api/v1') {
    this.baseURL = baseURL;
  }

  /**
   * Suggest samples using recommendation algorithm
   */
  async suggestSamples(request: SuggestRequest): Promise<SuggestResponse> {
    try {
      const response = await fetch(`${this.baseURL}/recommendation/suggest`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(request),
      });

      if (!response.ok) {
        const error = await this.handleErrorResponse(response);
        throw error;
      }

      const data: SuggestResponse = await response.json();
      return data;
    } catch (error) {
      throw this.handleError(error);
    }
  }

  /**
   * Submit user feedback for recommended samples
   */
  async submitFeedback(request: FeedbackRequest): Promise<FeedbackResponse> {
    try {
      const response = await fetch(`${this.baseURL}/recommendation/feedback`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(request),
      });

      if (!response.ok) {
        const error = await this.handleErrorResponse(response);
        throw error;
      }

      const data: FeedbackResponse = await response.json();
      return data;
    } catch (error) {
      throw this.handleError(error);
    }
  }

  /**
   * Detect anomalies using trajectory analysis
   */
  async detectAnomalies(request: AnomalyDetectRequest): Promise<AnomalyDetectResponse> {
    try {
      const response = await fetch(`${this.baseURL}/recommendation/anomaly/detect`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(request),
      });

      if (!response.ok) {
        const error = await this.handleErrorResponse(response);
        throw error;
      }

      const data: AnomalyDetectResponse = await response.json();
      return data;
    } catch (error) {
      throw this.handleError(error);
    }
  }

  /**
   * Handle error response from API
   */
  private async handleErrorResponse(response: Response): Promise<APIError> {
    let message = 'An error occurred';
    let detail: string | undefined;

    try {
      const errorData = await response.json();
      message = errorData.message || errorData.detail || message;
      detail = errorData.detail;
    } catch {
      // If response is not JSON, use status text
      message = response.statusText || message;
    }

    return {
      message,
      status: response.status,
      detail,
    };
  }

  /**
   * Handle generic errors
   */
  private handleError(error: any): APIError {
    if (error.message && error.status) {
      // Already an APIError
      return error as APIError;
    }

    // Network error or other error
    return {
      message: error.message || 'Network error occurred',
      status: 0,
    };
  }
}

// ============================================================================
// Singleton Instance
// ============================================================================

export const recommendationAPI = new RecommendationAPI();

// ============================================================================
// Error Handling Utilities
// ============================================================================

/**
 * Get user-friendly error message based on status code
 */
export function getUserFriendlyErrorMessage(error: APIError): string {
  switch (error.status) {
    case 0:
      return 'Network error. Please check your connection and try again.';
    case 400:
      return `Invalid request: ${error.message}`;
    case 404:
      return 'Resource not found. Please check your task ID and epoch.';
    case 500:
      return 'Server error. Please try again later.';
    case 503:
      return 'Service temporarily unavailable. Please try again later.';
    default:
      return error.message || 'An unexpected error occurred';
  }
}

/**
 * Check if error is a network error
 */
export function isNetworkError(error: APIError): boolean {
  return error.status === 0;
}

/**
 * Check if error is a client error (4xx)
 */
export function isClientError(error: APIError): boolean {
  return error.status >= 400 && error.status < 500;
}

/**
 * Check if error is a server error (5xx)
 */
export function isServerError(error: APIError): boolean {
  return error.status >= 500 && error.status < 600;
}
