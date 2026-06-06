import React, { useEffect, useState } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import { 
  Card, 
  Button, 
  Table, 
  Space, 
  Typography, 
  Progress,
  Tag,
  Modal,
  Form,
  Select,
  InputNumber,
  message,
  Popconfirm,
  Descriptions,
  Row,
  Col
} from 'antd';
import { 
  PlayCircleOutlined,
  PauseCircleOutlined,
  StopOutlined,
  EyeOutlined,
  DeleteOutlined,
  PlusOutlined,
  SyncOutlined,
  CheckCircleOutlined,
  CloseCircleOutlined,
  ClockCircleOutlined
} from '@ant-design/icons';

import { RootState, AppDispatch } from '../store/store';
import { 
  startTraining,
  fetchTrainingTasks,
  cancelTraining,
  setCurrentTask,
  clearError,
  TrainingConfig
} from '../store/slices/trainingSlice';
import { fetchDatasets } from '../store/slices/datasetSlice';

const { Title, Paragraph } = Typography;
const { Option } = Select;

const TrainingPage: React.FC = () => {
  const dispatch = useDispatch<AppDispatch>();
  const [isModalVisible, setIsModalVisible] = useState(false);
  const [form] = Form.useForm();
  
  const { 
    tasks, 
    currentTask, 
    loading, 
    error,
    realTimeUpdates 
  } = useSelector((state: RootState) => state.training);
  
  const { datasets } = useSelector((state: RootState) => state.dataset);
  const { connected } = useSelector((state: RootState) => state.websocket);

  useEffect(() => {
    dispatch(fetchTrainingTasks());
    dispatch(fetchDatasets());
  }, [dispatch]);

  // Poll for training task updates every 3 seconds
  useEffect(() => {
    const interval = setInterval(() => {
      // Always poll to get latest status
      dispatch(fetchTrainingTasks());
    }, 3000); // Poll every 3 seconds

    return () => clearInterval(interval);
  }, [dispatch]);

  useEffect(() => {
    if (error) {
      message.error(error);
      dispatch(clearError());
    }
  }, [error, dispatch]);

  const handleStartTraining = async (values: any) => {
    try {
      const config: TrainingConfig = {
        epochs: values.epochs,
        lambda1: values.lambda1,
        lambda2: values.lambda2,
        encoder_dims: [512, 256, 256, 256, 256, 2],
        decoder_dims: [2, 256, 256, 256, 256, 512],
        n_neighbors: values.n_neighbors,
        max_epoch: values.max_epoch,
        patience: values.patience,
      };

      await dispatch(startTraining({
        dataset_path: values.dataset_path,
        training_mode: values.training_mode,
        config
      })).unwrap();

      message.success('训练任务创建成功！');
      setIsModalVisible(false);
      form.resetFields();
      dispatch(fetchTrainingTasks());
    } catch (error) {
      message.error(`创建训练任务失败: ${error}`);
    }
  };

  const handleCancelTraining = async (taskId: string) => {
    try {
      await dispatch(cancelTraining(taskId)).unwrap();
      message.success('训练任务已取消');
      dispatch(fetchTrainingTasks());
    } catch (error) {
      message.error(`取消训练任务失败: ${error}`);
    }
  };

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'running':
        return <SyncOutlined spin style={{ color: '#1890ff' }} />;
      case 'completed':
        return <CheckCircleOutlined style={{ color: '#52c41a' }} />;
      case 'failed':
        return <CloseCircleOutlined style={{ color: '#ff4d4f' }} />;
      case 'cancelled':
        return <CloseCircleOutlined style={{ color: '#faad14' }} />;
      default:
        return <ClockCircleOutlined style={{ color: '#d9d9d9' }} />;
    }
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'running':
        return 'processing';
      case 'completed':
        return 'success';
      case 'failed':
        return 'error';
      case 'cancelled':
        return 'warning';
      default:
        return 'default';
    }
  };

  const columns = [
    {
      title: '任务ID',
      dataIndex: 'task_id',
      key: 'task_id',
      render: (taskId: string) => (
        <code style={{ fontSize: '12px' }}>{taskId.slice(0, 8)}...</code>
      ),
    },
    {
      title: '训练模式',
      dataIndex: 'mode',
      key: 'mode',
      render: (mode: string) => (
        <Tag color={mode === 'proxy' ? 'blue' : 'green'}>
          {mode === 'proxy' ? 'Proxy模式' : 'Active Learning'}
        </Tag>
      ),
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      render: (status: string) => (
        <Space>
          {getStatusIcon(status)}
          <Tag color={getStatusColor(status)}>{status}</Tag>
        </Space>
      ),
    },
    {
      title: '进度',
      key: 'progress',
      render: (_: any, record: any) => {
        const realTimeData = realTimeUpdates[record.task_id];
        const progress = realTimeData?.progress || record.progress || 0;
        const currentEpoch = realTimeData?.current_epoch || record.current_epoch || 0;
        const totalEpochs = record.total_epochs || 0;
        
        // Debug log
        if (record.task_id.startsWith('33efa817')) {
          console.log('[Progress Render]', {
            taskId: record.task_id.slice(0, 8),
            recordProgress: record.progress,
            realTimeProgress: realTimeData?.progress,
            finalProgress: progress,
            currentEpoch,
            totalEpochs,
            realTimeUpdates: Object.keys(realTimeUpdates).length
          });
        }
        
        return (
          <div style={{ minWidth: 150 }}>
            <div style={{ marginBottom: 4 }}>
              <Progress 
                percent={progress} 
                size="small" 
                status={record.status === 'failed' ? 'exception' : 'active'}
              />
            </div>
            <div style={{ fontSize: '12px', color: '#666', display: 'flex', justifyContent: 'space-between' }}>
              <span>当前轮次: {currentEpoch}/{totalEpochs}</span>
              <span>{progress}%</span>
            </div>
          </div>
        );
      },
    },
    {
      title: '实时指标',
      key: 'metrics',
      render: (_: any, record: any) => {
        const realTimeData = realTimeUpdates[record.task_id];
        if (!realTimeData || record.status !== 'running') {
          return <span style={{ color: '#999' }}>-</span>;
        }
        
        return (
          <div style={{ fontSize: '12px' }}>
            {realTimeData.loss && (
              <div>Loss: {realTimeData.loss.toFixed(4)}</div>
            )}
            {connected && (
              <div className="real-time-indicator">实时更新</div>
            )}
          </div>
        );
      },
    },
    {
      title: '开始时间',
      dataIndex: 'started_at',
      key: 'started_at',
      render: (startedAt: string) => 
        startedAt ? new Date(startedAt).toLocaleString() : '-',
    },
    {
      title: '操作',
      key: 'actions',
      render: (_: any, record: any) => (
        <Space>
          <Button
            type="text"
            icon={<EyeOutlined />}
            size="small"
            onClick={() => dispatch(setCurrentTask(record))}
          >
            详情
          </Button>
          {record.status === 'running' && (
            <Popconfirm
              title="确定要取消这个训练任务吗？"
              onConfirm={() => handleCancelTraining(record.task_id)}
              okText="确定"
              cancelText="取消"
            >
              <Button
                type="text"
                danger
                icon={<StopOutlined />}
                size="small"
              >
                取消
              </Button>
            </Popconfirm>
          )}
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 24 }}>
        <Title level={2}>训练任务管理</Title>
        <Paragraph>
          创建和管理深度学习模型的训练任务。支持Proxy模式和Active Learning模式。
        </Paragraph>
      </div>

      {/* Action Bar */}
      <Card style={{ marginBottom: 24 }}>
        <Space>
          <Button
            type="primary"
            icon={<PlusOutlined />}
            onClick={() => setIsModalVisible(true)}
            disabled={datasets.length === 0}
          >
            创建训练任务
          </Button>
          <Button
            icon={<SyncOutlined />}
            onClick={() => dispatch(fetchTrainingTasks())}
            loading={loading}
          >
            刷新
          </Button>
          {datasets.length === 0 && (
            <span style={{ color: '#999', fontSize: '14px' }}>
              请先上传数据集
            </span>
          )}
        </Space>
      </Card>

      {/* Training Tasks Table */}
      <Card title="训练任务列表">
        <Table
          columns={columns}
          dataSource={tasks}
          rowKey="task_id"
          loading={loading}
          pagination={{
            pageSize: 10,
            showSizeChanger: true,
            showQuickJumper: true,
            showTotal: (total, range) => 
              `第 ${range[0]}-${range[1]} 条，共 ${total} 条任务`,
          }}
          locale={{
            emptyText: '暂无训练任务，请创建新的训练任务'
          }}
        />
      </Card>

      {/* Task Details Modal */}
      {currentTask && (
        <Modal
          title="训练任务详情"
          open={!!currentTask}
          onCancel={() => dispatch(setCurrentTask(null))}
          footer={[
            <Button key="close" onClick={() => dispatch(setCurrentTask(null))}>
              关闭
            </Button>
          ]}
          width={800}
        >
          <Descriptions bordered column={2}>
            <Descriptions.Item label="任务ID" span={2}>
              <code>{currentTask.task_id}</code>
            </Descriptions.Item>
            <Descriptions.Item label="训练模式">
              <Tag color={currentTask.mode === 'proxy' ? 'blue' : 'green'}>
                {currentTask.mode === 'proxy' ? 'Proxy模式' : 'Active Learning'}
              </Tag>
            </Descriptions.Item>
            <Descriptions.Item label="状态">
              <Space>
                {getStatusIcon(currentTask.status)}
                <Tag color={getStatusColor(currentTask.status)}>
                  {currentTask.status}
                </Tag>
              </Space>
            </Descriptions.Item>
            <Descriptions.Item label="进度">
              {currentTask.progress}% ({currentTask.current_epoch}/{currentTask.total_epochs} epochs)
            </Descriptions.Item>
            <Descriptions.Item label="开始时间">
              {currentTask.started_at ? new Date(currentTask.started_at).toLocaleString() : '-'}
            </Descriptions.Item>
            <Descriptions.Item label="完成时间">
              {currentTask.completed_at ? new Date(currentTask.completed_at).toLocaleString() : '-'}
            </Descriptions.Item>
          </Descriptions>
          
          {realTimeUpdates[currentTask.task_id] && (
            <Card title="实时指标" style={{ marginTop: 16 }}>
              <Row gutter={16}>
                <Col span={12}>
                  <Descriptions size="small">
                    <Descriptions.Item label="当前Loss">
                      {realTimeUpdates[currentTask.task_id].loss?.toFixed(4) || '-'}
                    </Descriptions.Item>
                    <Descriptions.Item label="当前Epoch">
                      {realTimeUpdates[currentTask.task_id].current_epoch || '-'}
                    </Descriptions.Item>
                  </Descriptions>
                </Col>
                <Col span={12}>
                  <div className="real-time-indicator">
                    实时数据更新中...
                  </div>
                </Col>
              </Row>
            </Card>
          )}
        </Modal>
      )}

      {/* Create Training Task Modal */}
      <Modal
        title="创建训练任务"
        open={isModalVisible}
        onCancel={() => {
          setIsModalVisible(false);
          form.resetFields();
        }}
        footer={null}
        width={600}
      >
        <Form
          form={form}
          layout="vertical"
          onFinish={handleStartTraining}
          initialValues={{
            training_mode: 'proxy',
            epochs: 1,  // 极速测试：1 个 epoch
            lambda1: 1.0,
            lambda2: 1.0,
            n_neighbors: 15,
            max_epoch: 3,  // 极速测试：减少到 3
            patience: 1,  // 极速测试：减少到 1
          }}
        >
          <Form.Item
            name="dataset_path"
            label="选择数据集"
            rules={[{ required: true, message: '请选择数据集' }]}
          >
            <Select placeholder="选择要训练的数据集">
              {datasets.map(dataset => (
                <Option key={dataset.name || dataset.filename} value={dataset.path || dataset.filename}>
                  {dataset.name || dataset.filename}
                </Option>
              ))}
            </Select>
          </Form.Item>

          <Form.Item
            name="training_mode"
            label="训练模式"
            rules={[{ required: true, message: '请选择训练模式' }]}
          >
            <Select>
              <Option value="proxy">Proxy模式</Option>
              <Option value="active_learning">Active Learning模式</Option>
            </Select>
          </Form.Item>

          <Row gutter={16}>
            <Col span={12}>
              <Form.Item
                name="epochs"
                label="训练轮数"
                rules={[{ required: true, message: '请输入训练轮数' }]}
              >
                <InputNumber min={1} max={100} style={{ width: '100%' }} />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item
                name="n_neighbors"
                label="邻居数量"
                rules={[{ required: true, message: '请输入邻居数量' }]}
              >
                <InputNumber min={5} max={50} style={{ width: '100%' }} />
              </Form.Item>
            </Col>
          </Row>

          <Row gutter={16}>
            <Col span={12}>
              <Form.Item
                name="lambda1"
                label="Lambda1"
                rules={[{ required: true, message: '请输入Lambda1' }]}
              >
                <InputNumber min={0} max={10} step={0.1} style={{ width: '100%' }} />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item
                name="lambda2"
                label="Lambda2"
                rules={[{ required: true, message: '请输入Lambda2' }]}
              >
                <InputNumber min={0} max={10} step={0.1} style={{ width: '100%' }} />
              </Form.Item>
            </Col>
          </Row>

          <Form.Item>
            <Space>
              <Button type="primary" htmlType="submit" loading={loading}>
                开始训练
              </Button>
              <Button onClick={() => {
                setIsModalVisible(false);
                form.resetFields();
              }}>
                取消
              </Button>
            </Space>
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default TrainingPage;