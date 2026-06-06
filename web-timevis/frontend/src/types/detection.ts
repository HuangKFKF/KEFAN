/**
 * Detection task type definitions
 */

export type TaskType = 'classification' | 'detection';

export interface DetectionInstance {
  index: number;
  embedding: [number, number];
  bbox: [number, number, number, number]; // [x1, y1, x2, y2]
  label: string;
  score: number;
  image_id: number;
  color: [number, number, number]; // RGB
}

export interface VisualizationData {
  task_id: string;
  epoch: number;
  task_type: TaskType;
  total_epochs: number;
  embedding_2d: number[][];
  background_image: string;
  grid?: number[];
  labels: string[];
  label_colors: number[][];
  
  // Classification-specific fields
  predictions?: string[];
  model_path?: string;
  train_accuracy?: number;
  test_accuracy?: number;
  train_num?: number;
  test_num?: number;
  classes?: string[];
  
  // Detection-specific fields
  bounding_boxes?: number[][];
  detection_scores?: number[];
  image_ids?: number[];
  matched_ious?: number[];
  matched_pred_labels?: Array<number | string>;
  detection_status?: number[];
  background_flip_y?: boolean;
  background_source?: string;
  num_instances?: number;
}

export interface DetectionImage {
  image_url: string;
  width: number;
  height: number;
  format: string;
}

export interface DetectionVisualizationProps {
  data: VisualizationData;
  onInstanceSelect?: (instance: DetectionInstance) => void;
}

export interface TaskTypeIndicatorProps {
  taskType: TaskType;
  size?: 'small' | 'default' | 'large';
}
