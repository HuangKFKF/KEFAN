/**
 * QueryResultsPanel - Display recommendation results with feedback controls
 */
import React, { useMemo, useState, useCallback } from 'react';
import { Card, Radio, Button, Space, Tag, Typography, Image, Spin } from 'antd';
import { CheckOutlined, CloseOutlined, ReloadOutlined } from '@ant-design/icons';
import axios from '../../config/axios';
import { useAppDispatch, useAppSelector } from '../../hooks/redux';
import {
  addFeedback,
  addBatchFeedback,
  fetchRecommendations,
  submitFeedback,
  selectSuggestedIndices,
  selectFeedbackMap,
  selectAcceptedIndices,
  selectRejectedIndices,
  selectLoading,
  selectRecommendation
} from '../../store/slices/recommendationSlice';
import './QueryResultsPanel.css';

const { Text } = Typography;

interface QueryResult {
  index: number;
  label: number | string;
  prediction: number | string;
  confidence: number;
  score: number;
  iou?: number;
  status?: number;
  feedback: 'accept' | 'reject' | 'pending';
}

interface QueryResultsPanelProps {
  taskId: string;
  currentEpoch: number;
  onShowSelection?: () => void;
}

const QueryResultsPanel: React.FC<QueryResultsPanelProps> = ({
  taskId,
  currentEpoch,
  onShowSelection
}) => {
  const dispatch = useAppDispatch();
  const recommendation = useAppSelector(selectRecommendation);
  const suggestedIndices = useAppSelector(selectSuggestedIndices);
  const feedbackMap = useAppSelector(selectFeedbackMap);
  const acceptedIndices = useAppSelector(selectAcceptedIndices);
  const rejectedIndices = useAppSelector(selectRejectedIndices);
  const loading = useAppSelector(selectLoading);

  // Hover state for sample images
  const [hoveredSampleIndex, setHoveredSampleIndex] = useState<number | null>(null);
  const [hoveredSampleImage, setHoveredSampleImage] = useState<string | null>(null);
  const [loadingHoveredImage, setLoadingHoveredImage] = useState(false);
  const [hoverPosition, setHoverPosition] = useState<{ x: number; y: number } | null>(null);

  // Prepare table data
  const tableData: QueryResult[] = useMemo(() => {
    return suggestedIndices.map((index, i) => ({
      index,
      label: recommendation.labels[i] ?? 'unknown',
      prediction: recommendation.predictions[i] ?? 'unknown',
      confidence: recommendation.confidences[i] ?? 0,
      score: recommendation.scores[i] ?? 0,
      iou: recommendation.matched_ious?.[i],
      status: recommendation.detection_status?.[i],
      feedback: feedbackMap[index] || 'pending'
    }));
  }, [suggestedIndices, recommendation, feedbackMap]);

  // Load sprite image for hovered sample
  const loadHoveredSampleImage = useCallback(async (sampleIndex: number, imageId?: number) => {
    setLoadingHoveredImage(true);
    try {
      // Check if it's a detection task
      const isDetection = recommendation.metadata?.task_type === 'detection';
      
      if (isDetection && imageId !== undefined) {
        const response = await axios.get(`/api/v1/visualization/${taskId}/image/${imageId}`, {
          params: {
            epoch: currentEpoch,
            instance_index: sampleIndex,
            draw_boxes: true
          }
        });
        setHoveredSampleImage(response.data.image_url);
      } else {
        const response = await axios.get(`/api/v1/visualization/${taskId}/sprite/${sampleIndex}`);
        setHoveredSampleImage(response.data.imgUrl);
      }
    } catch (error) {
      console.error('Failed to load hovered sample image:', error);
      setHoveredSampleImage(null);
    } finally {
      setLoadingHoveredImage(false);
    }
  }, [taskId, recommendation, currentEpoch]);

  // Handle sample card hover
  const handleSampleHover = (event: React.MouseEvent, sampleIndex: number, imageId?: number) => {
    setHoveredSampleIndex(sampleIndex);
    setHoverPosition({
      x: event.clientX,
      y: event.clientY
    });
    loadHoveredSampleImage(sampleIndex, imageId);
  };

  // Handle sample card unhover
  const handleSampleUnhover = () => {
    setHoveredSampleIndex(null);
    setHoveredSampleImage(null);
    setHoverPosition(null);
  };

  // Handle single feedback change
  const handleFeedbackChange = (index: number, type: 'accept' | 'reject') => {
    dispatch(addFeedback({ index, type }));
  };

  // Handle batch accept
  const handleBatchAccept = () => {
    const indices = suggestedIndices.filter(idx => feedbackMap[idx] !== 'reject');
    dispatch(addBatchFeedback({ indices, type: 'accept' }));
  };

  // Handle batch reject
  const handleBatchReject = () => {
    const indices = suggestedIndices.filter(idx => feedbackMap[idx] !== 'accept');
    dispatch(addBatchFeedback({ indices, type: 'reject' }));
  };

  // Handle more recommend (with feedback)
  const handleMoreRecommend = async () => {
    // Submit current feedback first
    if (acceptedIndices.length > 0 || rejectedIndices.length > 0) {
      await dispatch(submitFeedback({
        task_id: taskId,
        epoch: currentEpoch,
        accepted_indices: acceptedIndices,
        rejected_indices: rejectedIndices,
        session_id: recommendation.sessionId || undefined
      }));
    }

    // Fetch new recommendations
    dispatch(fetchRecommendations({
      task_id: taskId,
      epoch: currentEpoch,
      strategy: recommendation.strategy,
      budget: recommendation.budget,
      accepted_indices: acceptedIndices,
      rejected_indices: rejectedIndices
    }));
  };

  // Count feedback
  const acceptCount = tableData.filter(r => r.feedback === 'accept').length;
  const rejectCount = tableData.filter(r => r.feedback === 'reject').length;
  const pendingCount = tableData.filter(r => r.feedback === 'pending').length;
  const isDetection = recommendation.metadata?.task_type === 'detection';

  return (
    <div className="query-results-panel-right">
      <div className="panel-header">
        <Text strong>Recommended Samples</Text>
        <Text type="secondary" style={{ fontSize: 12 }}>
          {tableData.length} samples
        </Text>
      </div>

      <Space direction="vertical" style={{ width: '100%', padding: '12px' }} size="small">
        {/* Action buttons */}
        <Space wrap size="small">
          <Button
            icon={<CheckOutlined />}
            onClick={handleBatchAccept}
            disabled={loading || tableData.length === 0}
            size="small"
          >
            Accept All
          </Button>
          <Button
            icon={<CloseOutlined />}
            onClick={handleBatchReject}
            disabled={loading || tableData.length === 0}
            size="small"
          >
            Reject All
          </Button>
        </Space>

        <Button
          type="primary"
          icon={<ReloadOutlined />}
          onClick={handleMoreRecommend}
          loading={loading}
          disabled={tableData.length === 0}
          size="small"
          block
        >
          More Recommend
        </Button>

        {/* Feedback summary */}
        <div style={{ padding: '8px 0' }}>
          <Space direction="vertical" size="small" style={{ width: '100%' }}>
            <Text type="secondary" style={{ fontSize: 12 }}>
              <Tag color="green">{acceptCount}</Tag> Accepted
            </Text>
            <Text type="secondary" style={{ fontSize: 12 }}>
              <Tag color="red">{rejectCount}</Tag> Rejected
            </Text>
            <Text type="secondary" style={{ fontSize: 12 }}>
              <Tag>{pendingCount}</Tag> Pending
            </Text>
          </Space>
        </div>

        {/* Results list */}
        <div className="results-list">
          {tableData.map((record) => (
            <Card
              key={record.index}
              size="small"
              className="result-item"
              hoverable
              onMouseEnter={(e) => handleSampleHover(e, record.index, recommendation.image_ids?.[suggestedIndices.indexOf(record.index)])}
              onMouseLeave={handleSampleUnhover}
            >
              <Space direction="vertical" size="small" style={{ width: '100%' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <Text strong>Index: {record.index}</Text>
                  <Tag color={String(record.prediction) === String(record.label) ? 'green' : 'red'}>
                    Pred: {record.prediction}
                  </Tag>
                </div>
                
                <div>
                  <Text type="secondary" style={{ fontSize: 12 }}>
                    GT: <Tag color="blue" style={{ fontSize: 11 }}>{record.label}</Tag>
                  </Text>
                  <Text type="secondary" style={{ fontSize: 12, marginLeft: 8 }}>
                    Conf: {(record.confidence * 100).toFixed(1)}%
                  </Text>
                </div>

                <div>
                  <Text type="secondary" style={{ fontSize: 12 }}>
                    Score: {record.score.toFixed(3)}
                  </Text>
                  {isDetection && record.iou !== undefined && (
                    <Text type="secondary" style={{ fontSize: 12, marginLeft: 8 }}>
                      IoU: {Number(record.iou).toFixed(3)}
                    </Text>
                  )}
                </div>

                <Radio.Group
                  value={record.feedback === 'pending' ? undefined : record.feedback}
                  onChange={(e) => handleFeedbackChange(record.index, e.target.value)}
                  size="small"
                  style={{ width: '100%' }}
                >
                  <Radio.Button value="accept" style={{ width: '50%', textAlign: 'center' }}>
                    <CheckOutlined /> Accept
                  </Radio.Button>
                  <Radio.Button value="reject" style={{ width: '50%', textAlign: 'center' }}>
                    <CloseOutlined /> Reject
                  </Radio.Button>
                </Radio.Group>
              </Space>
            </Card>
          ))}
        </div>

        {/* Hover Image Tooltip */}
        {hoveredSampleIndex !== null && hoverPosition && (
          <div
            style={{
              position: 'fixed',
              left: hoverPosition.x + 15,
              top: hoverPosition.y + 15,
              zIndex: 2000,
              background: 'white',
              borderRadius: 4,
              boxShadow: '0 4px 12px rgba(0, 0, 0, 0.15)',
              padding: 8,
              maxWidth: 200,
              pointerEvents: 'none'
            }}
          >
            {loadingHoveredImage ? (
              <div style={{ textAlign: 'center', padding: 20 }}>
                <Spin size="small" />
              </div>
            ) : hoveredSampleImage ? (
              <Image
                src={hoveredSampleImage}
                alt={`Sample ${hoveredSampleIndex}`}
                width={180}
                preview={false}
                style={{ 
                  border: '1px solid #e8e8e8',
                  borderRadius: 4
                }}
              />
            ) : (
              <div style={{ fontSize: 11, color: '#999', padding: 10 }}>
                No image available
              </div>
            )}
          </div>
        )}
      </Space>
    </div>
  );
};

export default QueryResultsPanel;
