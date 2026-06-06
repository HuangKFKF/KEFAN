import React, { useEffect, useState } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import { 
  Card, 
  Select, 
  Button, 
  Space, 
  Typography, 
  Slider,
  Row,
  Col,
  Spin,
  message,
  Switch,
  InputNumber
} from 'antd';
import { 
  PlayCircleOutlined,
  PauseCircleOutlined,
  StepBackwardOutlined,
  StepForwardOutlined,
  BarChartOutlined,
  DotChartOutlined
} from '@ant-design/icons';
import Plot from 'react-plotly.js';

import { RootState, AppDispatch } from '../store/store';
import { 
  fetchEmbeddingData,
  fetchAnimationData,
  fetchTrainingMetrics,
  setCurrentTaskId,
  setCurrentEpoch,
  setIsPlaying,
  setPlaybackSpeed,
  nextEpoch,
  previousEpoch,
  clearError
} from '../store/slices/visualizationSlice';
import { fetchTrainingTasks } from '../store/slices/trainingSlice';

const { Title, Paragraph } = Typography;
const { Option } = Select;

const VisualizationPage: React.FC = () => {
  const dispatch = useDispatch<AppDispatch>();
  const [animationInterval, setAnimationInterval] = useState<NodeJS.Timeout | null>(null);
  
  const { 
    embeddingData,
    animationData,
    metricsData,
    loading,
    error,
    currentTaskId,
    currentEpoch,
    isPlaying,
    playbackSpeed
  } = useSelector((state: RootState) => state.visualization);
  
  const { tasks } = useSelector((state: RootState) => state.training);

  useEffect(() => {
    dispatch(fetchTrainingTasks());
  }, [dispatch]);

  useEffect(() => {
    if (error) {
      message.error(error);
      dispatch(clearError());
    }
  }, [error, dispatch]);

  useEffect(() => {
    if (isPlaying && currentTaskId && animationData[currentTaskId]) {
      const interval = setInterval(() => {
        dispatch(nextEpoch());
      }, playbackSpeed);
      setAnimationInterval(interval);
    } else {
      if (animationInterval) {
        clearInterval(animationInterval);
        setAnimationInterval(null);
      }
    }

    return () => {
      if (animationInterval) {
        clearInterval(animationInterval);
      }
    };
  }, [isPlaying, playbackSpeed, currentTaskId, animationData, dispatch]);

  const handleTaskSelect = async (taskId: string) => {
    dispatch(setCurrentTaskId(taskId));
    
    try {
      // Fetch all visualization data for the selected task
      await Promise.all([
        dispatch(fetchEmbeddingData({ taskId })),
        dispatch(fetchAnimationData(taskId)),
        dispatch(fetchTrainingMetrics(taskId))
      ]);
    } catch (error) {
      message.error('获取可视化数据失败');
    }
  };

  const handleEpochChange = (epoch: number) => {
    dispatch(setCurrentEpoch(epoch));
    if (currentTaskId) {
      dispatch(fetchEmbeddingData({ taskId: currentTaskId, epoch }));
    }
  };

  const togglePlayback = () => {
    dispatch(setIsPlaying(!isPlaying));
  };

  const handleSpeedChange = (speed: number) => {
    dispatch(setPlaybackSpeed(speed));
  };

  const completedTasks = tasks.filter(task => task.status === 'completed');
  const currentEmbedding = currentTaskId ? embeddingData[currentTaskId] : null;
  const currentAnimation = currentTaskId ? animationData[currentTaskId] : null;
  const currentMetrics = currentTaskId ? metricsData[currentTaskId] : null;

  // Get current frame data for animation
  const getCurrentFrameData = () => {
    if (!currentAnimation || !currentAnimation.animation_frames) {
      return null;
    }
    
    const frameIndex = currentEpoch - 1;
    if (frameIndex >= 0 && frameIndex < currentAnimation.animation_frames.length) {
      return currentAnimation.animation_frames[frameIndex];
    }
    
    return null;
  };

  const currentFrame = getCurrentFrameData();

  // Prepare plot data
  const getPlotData = (): any[] => {
    const frameData = currentFrame || currentEmbedding;
    if (!frameData || !frameData.embedding) {
      return [];
    }

    const embedding = frameData.embedding;
    const labels = (frameData as any).labels || Array(embedding.length).fill(0);
    
    // Group points by label
    const labelGroups: { [key: number]: { x: number[], y: number[] } } = {};
    
    embedding.forEach((point: number[], index: number) => {
      const label = labels[index];
      if (!labelGroups[label]) {
        labelGroups[label] = { x: [], y: [] };
      }
      labelGroups[label].x.push(point[0]);
      labelGroups[label].y.push(point[1]);
    });

    // Convert to plotly format
    return Object.entries(labelGroups).map(([label, data]) => ({
      x: data.x,
      y: data.y,
      mode: 'markers' as const,
      type: 'scatter' as const,
      name: `Class ${label}`,
      marker: {
        size: 4,
        opacity: 0.7
      }
    }));
  };

  const getMetricsPlotData = (): any[] => {
    if (!currentMetrics) return [];

    const metrics = currentMetrics.metrics;
    const { epochs, train_loss, val_loss } = metrics;

    return [
      {
        x: epochs,
        y: train_loss,
        mode: 'lines+markers' as const,
        name: '训练损失',
        line: { color: '#1890ff' }
      },
      {
        x: epochs,
        y: val_loss,
        mode: 'lines+markers' as const,
        name: '验证损失',
        line: { color: '#ff4d4f' }
      }
    ];
  };

  const getAccuracyPlotData = (): any[] => {
    if (!currentMetrics) return [];

    const metrics = currentMetrics.metrics;
    const { epochs, train_accuracy, val_accuracy } = metrics;

    return [
      {
        x: epochs,
        y: train_accuracy,
        mode: 'lines+markers' as const,
        name: '训练准确率',
        line: { color: '#52c41a' }
      },
      {
        x: epochs,
        y: val_accuracy,
        mode: 'lines+markers' as const,
        name: '验证准确率',
        line: { color: '#faad14' }
      }
    ];
  };

  return (
    <div>
      <div style={{ marginBottom: 24 }}>
        <Title level={2}>可视化分析</Title>
        <Paragraph>
          查看训练过程的动态可视化，包括嵌入空间演化和训练指标变化。
        </Paragraph>
      </div>

      {/* Task Selection */}
      <Card title="选择训练任务" style={{ marginBottom: 24 }}>
        <Space>
          <Select
            style={{ width: 300 }}
            placeholder="选择已完成的训练任务"
            value={currentTaskId}
            onChange={handleTaskSelect}
            loading={loading}
          >
            {completedTasks.map(task => (
              <Option key={task.task_id} value={task.task_id}>
                {task.task_id.slice(0, 8)}... ({task.mode})
              </Option>
            ))}
          </Select>
          {completedTasks.length === 0 && (
            <span style={{ color: '#999' }}>暂无已完成的训练任务</span>
          )}
        </Space>
      </Card>

      {currentTaskId && (
        <>
          {/* Animation Controls */}
          <Card title="动画控制" style={{ marginBottom: 24 }}>
            <Row gutter={16} align="middle">
              <Col>
                <Space>
                  <Button
                    icon={<StepBackwardOutlined />}
                    onClick={() => dispatch(previousEpoch())}
                    disabled={currentEpoch <= 1}
                  />
                  <Button
                    type={isPlaying ? "default" : "primary"}
                    icon={isPlaying ? <PauseCircleOutlined /> : <PlayCircleOutlined />}
                    onClick={togglePlayback}
                    disabled={!currentAnimation}
                  >
                    {isPlaying ? '暂停' : '播放'}
                  </Button>
                  <Button
                    icon={<StepForwardOutlined />}
                    onClick={() => dispatch(nextEpoch())}
                    disabled={!currentAnimation || currentEpoch >= (currentAnimation?.animation_frames?.length || 0)}
                  />
                </Space>
              </Col>
              <Col flex={1}>
                <div style={{ margin: '0 16px' }}>
                  <Slider
                    min={1}
                    max={currentAnimation?.animation_frames?.length || 1}
                    value={currentEpoch}
                    onChange={handleEpochChange}
                    disabled={!currentAnimation}
                    tooltip={{ formatter: (value) => `Epoch ${value}` }}
                  />
                </div>
              </Col>
              <Col>
                <Space align="center">
                  <span>播放速度:</span>
                  <InputNumber
                    min={100}
                    max={3000}
                    step={100}
                    value={playbackSpeed}
                    onChange={(value) => value && handleSpeedChange(value)}
                    formatter={value => `${value}ms`}
                    style={{ width: 80 }}
                  />
                </Space>
              </Col>
            </Row>
          </Card>

          {/* Visualization Content */}
          <Row gutter={16}>
            {/* Embedding Visualization */}
            <Col xs={24} lg={12}>
              <Card 
                title={
                  <Space>
                    <DotChartOutlined />
                    嵌入空间可视化
                    {currentFrame && (
                      <span style={{ fontSize: '14px', fontWeight: 'normal', color: '#666' }}>
                        - Epoch {currentEpoch}
                      </span>
                    )}
                  </Space>
                }
                style={{ height: 500 }}
              >
                {loading ? (
                  <div style={{ textAlign: 'center', padding: '100px 0' }}>
                    <Spin size="large" />
                  </div>
                ) : (
                  <Plot
                    data={getPlotData()}
                    layout={{
                      title: '',
                      xaxis: { title: 'Dimension 1' },
                      yaxis: { title: 'Dimension 2' },
                      margin: { l: 50, r: 50, t: 50, b: 50 },
                      showlegend: true,
                      legend: { x: 1, y: 1 }
                    }}
                    style={{ width: '100%', height: '400px' }}
                    config={{ displayModeBar: false }}
                  />
                )}
              </Card>
            </Col>

            {/* Training Metrics */}
            <Col xs={24} lg={12}>
              <Card 
                title={
                  <Space>
                    <BarChartOutlined />
                    训练指标
                  </Space>
                }
                style={{ height: 500 }}
              >
                {loading ? (
                  <div style={{ textAlign: 'center', padding: '100px 0' }}>
                    <Spin size="large" />
                  </div>
                ) : currentMetrics ? (
                  <div>
                    <Plot
                      data={getMetricsPlotData()}
                      layout={{
                        title: '损失曲线',
                        xaxis: { title: 'Epoch' },
                        yaxis: { title: 'Loss' },
                        margin: { l: 50, r: 50, t: 50, b: 50 },
                        showlegend: true,
                        height: 180
                      }}
                      style={{ width: '100%', height: '180px' }}
                      config={{ displayModeBar: false }}
                    />
                    <Plot
                      data={getAccuracyPlotData()}
                      layout={{
                        title: '准确率曲线',
                        xaxis: { title: 'Epoch' },
                        yaxis: { title: 'Accuracy' },
                        margin: { l: 50, r: 50, t: 50, b: 50 },
                        showlegend: true,
                        height: 180
                      }}
                      style={{ width: '100%', height: '180px' }}
                      config={{ displayModeBar: false }}
                    />
                  </div>
                ) : (
                  <div style={{ textAlign: 'center', color: '#999', padding: '100px 0' }}>
                    暂无训练指标数据
                  </div>
                )}
              </Card>
            </Col>
          </Row>
        </>
      )}

      {!currentTaskId && completedTasks.length > 0 && (
        <Card>
          <div style={{ textAlign: 'center', color: '#999', padding: '60px 0' }}>
            <DotChartOutlined style={{ fontSize: '48px', marginBottom: '16px' }} />
            <div>请选择一个已完成的训练任务来查看可视化</div>
          </div>
        </Card>
      )}

      {completedTasks.length === 0 && (
        <Card>
          <div style={{ textAlign: 'center', color: '#999', padding: '60px 0' }}>
            <BarChartOutlined style={{ fontSize: '48px', marginBottom: '16px' }} />
            <div>暂无已完成的训练任务</div>
            <div style={{ marginTop: '8px' }}>请先创建并完成训练任务</div>
          </div>
        </Card>
      )}
    </div>
  );
};

export default VisualizationPage;