/**
 * AnomalyDetectionTab - Anomaly detection interface
 */
import React from 'react';
import { Space, Select, InputNumber, Button, Divider, Typography } from 'antd';
import { AlertOutlined } from '@ant-design/icons';
import { useAppDispatch, useAppSelector } from '../../hooks/redux';
import {
  setAnomalyStrategy,
  setBudget,
  detectAnomalies,
  selectAnomalyIndices,
  selectCleanIndices,
  selectLoading
} from '../../store/slices/recommendationSlice';

const { Option } = Select;
const { Text } = Typography;

interface AnomalyDetectionTabProps {
  taskId: string;
  currentEpoch: number;
  disabled?: boolean;
  compact?: boolean;
}

const AnomalyDetectionTab: React.FC<AnomalyDetectionTabProps> = ({
  taskId,
  currentEpoch,
  disabled = false,
  compact = false
}) => {
  const dispatch = useAppDispatch();
  const [strategy, setStrategyLocal] = React.useState<'tb_sampling' | 'feedback'>('tb_sampling');
  const [budget, setBudgetLocal] = React.useState<number>(10);
  const anomalyIndices = useAppSelector(selectAnomalyIndices);
  const cleanIndices = useAppSelector(selectCleanIndices);
  const loading = useAppSelector(selectLoading);

  const handleDetect = () => {
    dispatch(setAnomalyStrategy(strategy));
    dispatch(setBudget(budget));
    dispatch(detectAnomalies({
      task_id: taskId,
      epoch: currentEpoch,
      strategy,
      budget
    }));
  };

  // Compact mode - horizontal layout
  if (compact) {
    return (
      <Space size="small">
        <Select
          value={strategy}
          onChange={setStrategyLocal}
          style={{ width: 160 }}
          size="small"
          disabled={disabled || loading}
        >
          <Option value="tb_sampling">TB Sampling</Option>
          <Option value="feedback">Feedback</Option>
        </Select>

        <InputNumber
          min={1}
          max={100}
          value={budget}
          onChange={(value) => setBudgetLocal(value || 10)}
          style={{ width: 80 }}
          size="small"
          disabled={disabled || loading}
          placeholder="Budget"
        />

        <Button
          type="primary"
          danger
          icon={<AlertOutlined />}
          onClick={handleDetect}
          size="small"
          loading={loading}
          disabled={disabled}
        >
          Detect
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
          onChange={setStrategyLocal}
          style={{ width: '100%', marginTop: 8 }}
          disabled={disabled || loading}
        >
          <Option value="tb_sampling">
            TB Sampling
          </Option>
          <Option value="feedback">
            Feedback Sampling
          </Option>
        </Select>
        <Text type="secondary" style={{ fontSize: 12, display: 'block', marginTop: 4 }}>
          {strategy === 'tb_sampling' && 'Trajectory-based sampling (stateless)'}
          {strategy === 'feedback' && 'Feedback-based sampling (stateful)'}
        </Text>
      </div>

      <div>
        <Text strong>Budget:</Text>
        <InputNumber
          min={1}
          max={100}
          value={budget}
          onChange={(value) => setBudgetLocal(value || 10)}
          style={{ width: '100%', marginTop: 8 }}
          disabled={disabled || loading}
        />
        <Text type="secondary" style={{ fontSize: 12, display: 'block', marginTop: 4 }}>
          Number of anomalies to detect
        </Text>
      </div>

      <Divider style={{ margin: '8px 0' }} />

      <div>
        <Text type="secondary" style={{ fontSize: 12 }}>
          Detected: {anomalyIndices.length} anomalies, {cleanIndices.length} clean samples
        </Text>
      </div>

      <Button
        type="primary"
        danger
        icon={<AlertOutlined />}
        onClick={handleDetect}
        block
        loading={loading}
        disabled={disabled}
      >
        Detect Anomalies
      </Button>
    </Space>
  );
};

export default AnomalyDetectionTab;
