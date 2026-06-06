import React, { useEffect } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import { 
  Card, 
  Row, 
  Col, 
  Statistic, 
  Typography, 
  Space, 
  Button,
  Alert,
  Timeline,
  Tag
} from 'antd';
import {
  CloudUploadOutlined,
  ExperimentOutlined,
  BarChartOutlined,
  CheckCircleOutlined,
  ClockCircleOutlined,
  SyncOutlined,
  CloseCircleOutlined
} from '@ant-design/icons';

import { RootState, AppDispatch } from '../store/store';
import { fetchDatasets } from '../store/slices/datasetSlice';
import { fetchTrainingTasks } from '../store/slices/trainingSlice';

const { Title, Paragraph } = Typography;

const HomePage: React.FC = () => {
  const dispatch = useDispatch<AppDispatch>();
  
  const { datasets } = useSelector((state: RootState) => state.dataset);
  const { tasks } = useSelector((state: RootState) => state.training);
  const { connected } = useSelector((state: RootState) => state.websocket);

  useEffect(() => {
    dispatch(fetchDatasets());
    dispatch(fetchTrainingTasks());
  }, [dispatch]);

  const getTaskStatusIcon = (status: string) => {
    switch (status) {
      case 'completed':
        return <CheckCircleOutlined style={{ color: '#52c41a' }} />;
      case 'running':
        return <SyncOutlined spin style={{ color: '#1890ff' }} />;
      case 'failed':
        return <CloseCircleOutlined style={{ color: '#ff4d4f' }} />;
      case 'cancelled':
        return <CloseCircleOutlined style={{ color: '#faad14' }} />;
      default:
        return <ClockCircleOutlined style={{ color: '#d9d9d9' }} />;
    }
  };

  const getTaskStatusColor = (status: string) => {
    switch (status) {
      case 'completed':
        return 'success';
      case 'running':
        return 'processing';
      case 'failed':
        return 'error';
      case 'cancelled':
        return 'warning';
      default:
        return 'default';
    }
  };

  const runningTasks = tasks.filter(task => task.status === 'running');
  const completedTasks = tasks.filter(task => task.status === 'completed');
  const failedTasks = tasks.filter(task => task.status === 'failed');

  const recentTasks = [...tasks]
    .sort((a, b) => new Date(b.started_at || '').getTime() - new Date(a.started_at || '').getTime())
    .slice(0, 5);

  return (
    <div>
      <div style={{ marginBottom: 24 }}>
        <Title level={2}>欢迎使用 Time-Travelling Visualization Platform</Title>
        <Paragraph>
          这是一个强大的时间旅行可视化平台，支持深度学习模型训练过程的动态可视化。
          您可以上传数据集、启动训练任务，并实时观察模型的学习过程。
        </Paragraph>
      </div>

      {/* Connection Status */}
      <Alert
        message={
          <Space>
            <span>实时连接状态:</span>
            {connected ? (
              <Tag color="success" icon={<CheckCircleOutlined />}>已连接</Tag>
            ) : (
              <Tag color="error" icon={<CloseCircleOutlined />}>未连接</Tag>
            )}
          </Space>
        }
        type={connected ? "success" : "warning"}
        style={{ marginBottom: 24 }}
        showIcon
      />

      {/* Statistics Cards */}
      <Row gutter={[16, 16]} style={{ marginBottom: 24 }}>
        <Col xs={24} sm={12} md={6}>
          <Card>
            <Statistic
              title="数据集"
              value={datasets.length}
              prefix={<CloudUploadOutlined />}
              valueStyle={{ color: '#1890ff' }}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} md={6}>
          <Card>
            <Statistic
              title="运行中任务"
              value={runningTasks.length}
              prefix={<SyncOutlined spin />}
              valueStyle={{ color: '#1890ff' }}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} md={6}>
          <Card>
            <Statistic
              title="已完成任务"
              value={completedTasks.length}
              prefix={<CheckCircleOutlined />}
              valueStyle={{ color: '#52c41a' }}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} md={6}>
          <Card>
            <Statistic
              title="失败任务"
              value={failedTasks.length}
              prefix={<CloseCircleOutlined />}
              valueStyle={{ color: '#ff4d4f' }}
            />
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]}>
        {/* Quick Actions */}
        <Col xs={24} lg={12}>
          <Card title="快速操作" extra={<ExperimentOutlined />}>
            <Space direction="vertical" style={{ width: '100%' }}>
              <Button 
                type="primary" 
                icon={<CloudUploadOutlined />} 
                size="large"
                block
                onClick={() => window.location.href = '/upload'}
              >
                上传数据集
              </Button>
              <Button 
                icon={<ExperimentOutlined />} 
                size="large"
                block
                onClick={() => window.location.href = '/training'}
              >
                创建训练任务
              </Button>
              <Button 
                icon={<BarChartOutlined />} 
                size="large"
                block
                onClick={() => window.location.href = '/visualization'}
              >
                查看可视化
              </Button>
            </Space>
          </Card>
        </Col>

        {/* Recent Tasks */}
        <Col xs={24} lg={12}>
          <Card title="最近任务" extra={<ClockCircleOutlined />}>
            {recentTasks.length > 0 ? (
              <Timeline>
                {recentTasks.map((task) => (
                  <Timeline.Item
                    key={task.task_id}
                    dot={getTaskStatusIcon(task.status)}
                  >
                    <div>
                      <Space>
                        <strong>任务 {task.task_id.slice(0, 8)}</strong>
                        <Tag color={getTaskStatusColor(task.status)}>
                          {task.status}
                        </Tag>
                        <Tag>{task.mode}</Tag>
                      </Space>
                      <div style={{ fontSize: '12px', color: '#666', marginTop: 4 }}>
                        {task.status === 'running' && (
                          <span>进度: {task.progress}% ({task.current_epoch}/{task.total_epochs} epochs)</span>
                        )}
                        {task.started_at && (
                          <span>开始时间: {new Date(task.started_at).toLocaleString()}</span>
                        )}
                      </div>
                    </div>
                  </Timeline.Item>
                ))}
              </Timeline>
            ) : (
              <div style={{ textAlign: 'center', color: '#999', padding: '40px 0' }}>
                暂无训练任务
              </div>
            )}
          </Card>
        </Col>
      </Row>

      {/* System Information */}
      <Card title="系统信息" style={{ marginTop: 16 }}>
        <Row gutter={[16, 16]}>
          <Col xs={24} sm={8}>
            <Statistic
              title="API 状态"
              value="正常"
              valueStyle={{ color: '#52c41a' }}
            />
          </Col>
          <Col xs={24} sm={8}>
            <Statistic
              title="WebSocket 连接"
              value={connected ? "已连接" : "未连接"}
              valueStyle={{ color: connected ? '#52c41a' : '#ff4d4f' }}
            />
          </Col>
          <Col xs={24} sm={8}>
            <Statistic
              title="平台版本"
              value="v1.0.0"
              valueStyle={{ color: '#1890ff' }}
            />
          </Col>
        </Row>
      </Card>
    </div>
  );
};

export default HomePage;