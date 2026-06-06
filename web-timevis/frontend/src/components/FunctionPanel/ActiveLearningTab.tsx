/**
 * ActiveLearningTab - Active learning recommendation interface
 */
import React from 'react';
import { Space, Select, InputNumber, Button, Divider, Typography } from 'antd';
import { RocketOutlined } from '@ant-design/icons';
import { useAppDispatch, useAppSelector } from '../../hooks/redux';
import {
  setStrategy,
  setBudget,
  fetchRecommendations,
  selectStrategy,
  selectBudget,
  selectAcceptedIndices,
  selectRejectedIndices,
  selectLoading
} from '../../store/slices/recommendationSlice';

const { Option } = Select;
const { Text } = Typography;

interface ActiveLearningTabProps {
  taskId: string;
  currentEpoch: number;
  disabled?: boolean;
  compact?: boolean;
}

const ActiveLearningTab: React.FC<ActiveLearningTabProps> = ({
  taskId,
  currentEpoch,
  disabled = false,
  compact = false
}) => {
  const dispatch = useAppDispatch();
  const strategy = useAppSelector(selectStrategy);
  const budget = useAppSelector(selectBudget);
  const acceptedIndices = useAppSelector(selectAcceptedIndices);
  const rejectedIndices = useAppSelector(selectRejectedIndices);
  const loading = useAppSelector(selectLoading);

  const handleRecommend = () => {
    dispatch(fetchRecommendations({
      task_id: taskId,
      epoch: currentEpoch,
      strategy,
      budget,
      accepted_indices: acceptedIndices,
      rejected_indices: rejectedIndices
    }));
  };

  // Compact mode - horizontal layout
  if (compact) {
    return (
      <Space size="small">
        <Select
          value={strategy}
          onChange={(value) => dispatch(setStrategy(value))}
          style={{ width: 160 }}
          size="small"
          disabled={disabled || loading}
        >
          <Option value="interest_potential">Interest Potential</Option>
          <Option value="random">Random</Option>
          <Option value="uncertainty">Uncertainty</Option>
        </Select>

        <InputNumber
          min={1}
          max={100}
          value={budget}
          onChange={(value) => dispatch(setBudget(value || 10))}
          style={{ width: 80 }}
          size="small"
          disabled={disabled || loading}
          placeholder="Budget"
        />

        <Button
          type="primary"
          icon={<RocketOutlined />}
          onClick={handleRecommend}
          size="small"
          loading={loading}
          disabled={disabled}
        >
          Recommend
        </Button>
      </Space>
    );
  }

  // Full mode - vertical layout
  return (
    <Space direction="vertical" style={{ width: '100%' }} size="middle">
      <div>
        <Text strong>Strategy:</Text>
        <Select
          value={strategy}
          onChange={(value) => dispatch(setStrategy(value))}
          style={{ width: '100%', marginTop: 8 }}
          disabled={disabled || loading}
        >
          <Option value="interest_potential">
            Interest Potential
          </Option>
          <Option value="random">
            Random
          </Option>
          <Option value="uncertainty">
            Uncertainty
          </Option>
        </Select>
        <Text type="secondary" style={{ fontSize: 12, display: 'block', marginTop: 4 }}>
          {strategy === 'interest_potential' && 'Recommend based on uncertainty and trajectory features'}
          {strategy === 'random' && 'Random sampling from unlabeled samples'}
          {strategy === 'uncertainty' && 'Recommend samples with highest uncertainty'}
        </Text>
      </div>

      <div>
        <Text strong>Budget:</Text>
        <InputNumber
          min={1}
          max={100}
          value={budget}
          onChange={(value) => dispatch(setBudget(value || 10))}
          style={{ width: '100%', marginTop: 8 }}
          disabled={disabled || loading}
        />
        <Text type="secondary" style={{ fontSize: 12, display: 'block', marginTop: 4 }}>
          Number of samples to recommend
        </Text>
      </div>

      <Divider style={{ margin: '8px 0' }} />

      <div>
        <Text type="secondary" style={{ fontSize: 12 }}>
          Feedback: {acceptedIndices.length} accepted, {rejectedIndices.length} rejected
        </Text>
      </div>

      <Button
        type="primary"
        icon={<RocketOutlined />}
        onClick={handleRecommend}
        block
        loading={loading}
        disabled={disabled}
      >
        Recommend Samples
      </Button>
    </Space>
  );
};

export default ActiveLearningTab;
