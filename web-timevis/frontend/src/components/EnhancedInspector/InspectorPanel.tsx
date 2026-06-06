/**
 * InspectorPanel - Enhanced inspector with recommendation info
 */
import React, { useMemo } from 'react';
import { Card, Descriptions, Tag, Divider, Image, Empty, Space } from 'antd';
import { 
  CheckCircleOutlined, 
  CloseCircleOutlined, 
  QuestionCircleOutlined,
  StarOutlined,
  WarningOutlined
} from '@ant-design/icons';
import { useAppSelector } from '../../hooks/redux';
import {
  selectSuggestedIndices,
  selectFeedbackMap,
  selectAnomalyIndices,
  selectRecommendation
} from '../../store/slices/recommendationSlice';
import './InspectorPanel.css';

interface InspectorPanelProps {
  selectedIndex: number | null;
  taskId: string;
  labels?: number[];
  predictions?: number[];
  confidences?: number[];
}

const InspectorPanel: React.FC<InspectorPanelProps> = ({
  selectedIndex,
  taskId,
  labels,
  predictions,
  confidences
}) => {
  const recommendation = useAppSelector(selectRecommendation);
  const suggestedIndices = useAppSelector(selectSuggestedIndices);
  const feedbackMap = useAppSelector(selectFeedbackMap);
  const anomalyIndices = useAppSelector(selectAnomalyIndices);

  // Get recommendation info for selected sample
  const recommendationInfo = useMemo(() => {
    if (selectedIndex === null) return null;

    const suggestedIdx = suggestedIndices.indexOf(selectedIndex);
    if (suggestedIdx === -1) return null;

    return {
      score: recommendation.scores[suggestedIdx],
      strategy: recommendation.metadata.strategy || recommendation.strategy,
      isRecommended: true
    };
  }, [selectedIndex, suggestedIndices, recommendation]);

  // Get feedback status
  const feedbackStatus = useMemo(() => {
    if (selectedIndex === null) return null;
    return feedbackMap[selectedIndex] || 'pending';
  }, [selectedIndex, feedbackMap]);

  // Check if anomaly
  const isAnomaly = useMemo(() => {
    if (selectedIndex === null) return false;
    return anomalyIndices.includes(selectedIndex);
  }, [selectedIndex, anomalyIndices]);

  // Get sample data
  const sampleData = useMemo(() => {
    if (selectedIndex === null) return null;

    return {
      label: labels?.[selectedIndex],
      prediction: predictions?.[selectedIndex],
      confidence: confidences?.[selectedIndex]
    };
  }, [selectedIndex, labels, predictions, confidences]);

  // Render feedback status tag
  const renderFeedbackTag = () => {
    if (!feedbackStatus) return null;

    switch (feedbackStatus) {
      case 'accept':
        return (
          <Tag icon={<CheckCircleOutlined />} color="success">
            Accepted
          </Tag>
        );
      case 'reject':
        return (
          <Tag icon={<CloseCircleOutlined />} color="error">
            Rejected
          </Tag>
        );
      case 'pending':
        return (
          <Tag icon={<QuestionCircleOutlined />} color="default">
            Pending
          </Tag>
        );
      default:
        return null;
    }
  };

  // Render strategy tag
  const renderStrategyTag = () => {
    if (!recommendationInfo) return null;

    const strategyNames: Record<string, string> = {
      'interest_potential': 'Interest Potential',
      'random': 'Random',
      'uncertainty': 'Uncertainty',
      'tb_sampling': 'TB Sampling',
      'feedback': 'Feedback Sampling'
    };

    const strategyName = strategyNames[recommendationInfo.strategy] || recommendationInfo.strategy;

    return (
      <Tag color="blue">
        {strategyName}
      </Tag>
    );
  };

  if (selectedIndex === null) {
    return null;
  }

  return (
    <div className="inspector-panel-tooltip">
      <Space direction="vertical" size="small" style={{ width: '100%' }}>
        {/* Status Tags */}
        <Space size="small" wrap>
          {recommendationInfo && (
            <Tag icon={<StarOutlined />} color="orange" style={{ fontSize: 11 }}>
              Recommended
            </Tag>
          )}
          {isAnomaly && (
            <Tag icon={<WarningOutlined />} color="red" style={{ fontSize: 11 }}>
              Anomaly
            </Tag>
          )}
          {feedbackStatus && renderFeedbackTag()}
        </Space>

        {/* Sample Image - Smaller */}
        <div className="sample-image-container-small">
          <Image
            src={`/api/v1/visualization/${taskId}/sprite/${selectedIndex}`}
            alt={`Sample ${selectedIndex}`}
            width={120}
            height={120}
            preview={false}
            fallback="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
            style={{ objectFit: 'contain' }}
          />
        </div>

        {/* Compact Details */}
        <div style={{ fontSize: 12 }}>
          <div><strong>Index:</strong> {selectedIndex}</div>
          {sampleData?.label !== undefined && (
            <div><strong>Label:</strong> <Tag color="blue" style={{ fontSize: 11 }}>{sampleData.label}</Tag></div>
          )}
          {sampleData?.prediction !== undefined && (
            <div>
              <strong>Prediction:</strong>{' '}
              <Tag color={sampleData.prediction === sampleData.label ? 'green' : 'red'} style={{ fontSize: 11 }}>
                {sampleData.prediction}
              </Tag>
            </div>
          )}
          {sampleData?.confidence !== undefined && (
            <div><strong>Confidence:</strong> {(sampleData.confidence * 100).toFixed(1)}%</div>
          )}
          {recommendationInfo && (
            <div><strong>Score:</strong> {recommendationInfo.score.toFixed(4)}</div>
          )}
        </div>
      </Space>
    </div>
  );
};

export default InspectorPanel;
