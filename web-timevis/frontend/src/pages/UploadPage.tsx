import React, { useCallback, useEffect, useState } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import { 
  Card, 
  Upload, 
  Button, 
  Table, 
  Space, 
  Typography, 
  Progress,
  message,
  Popconfirm,
  Tag,
  Input,
  Form,
  Divider,
  List,
  Badge
} from 'antd';
import { 
  InboxOutlined, 
  DeleteOutlined,
  FileZipOutlined,
  CloudUploadOutlined,
  FolderOpenOutlined,
  CheckCircleOutlined,
  PlusOutlined,
  ExclamationCircleOutlined
} from '@ant-design/icons';
import { useDropzone } from 'react-dropzone';
import { useNavigate } from 'react-router-dom';
import axios from '../config/axios';

import { RootState, AppDispatch } from '../store/store';
import { 
  fetchDatasets, 
  uploadDataset, 
  deleteDataset,
  clearError 
} from '../store/slices/datasetSlice';

const { Title, Paragraph, Text } = Typography;
const { Dragger } = Upload;

interface LocalDataset {
  name: string;
  path: string;
  dataset: string;
  classes: string[];
  available_epochs: number[];
  task_type: string;
}

const UploadPage: React.FC = () => {
  const dispatch = useDispatch<AppDispatch>();
  const navigate = useNavigate();
  const [form] = Form.useForm();
  const [importing, setImporting] = useState(false);
  const [localDatasets, setLocalDatasets] = useState<LocalDataset[]>([]);
  const [loadingLocal, setLoadingLocal] = useState(false);
  
  const { 
    datasets, 
    loading, 
    error, 
    uploading, 
    uploadProgress 
  } = useSelector((state: RootState) => state.dataset);

  useEffect(() => {
    dispatch(fetchDatasets());
    fetchLocalRegistry();
  }, [dispatch]);

  useEffect(() => {
    if (error) {
      message.error(error);
      dispatch(clearError());
    }
  }, [error, dispatch]);

  const fetchLocalRegistry = async () => {
    setLoadingLocal(true);
    try {
      const res = await axios.get('/api/v1/datasets/local-registry');
      setLocalDatasets(res.data.datasets || []);
    } catch (e) {
      // ignore
    } finally {
      setLoadingLocal(false);
    }
  };

  const onDrop = useCallback((acceptedFiles: File[]) => {
    if (acceptedFiles.length > 0) {
      handleUpload(acceptedFiles[0]);
    }
  }, []);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      'application/zip': ['.zip'],
      'application/x-tar': ['.tar'],
      'application/gzip': ['.tar.gz'],
      'application/x-7z-compressed': ['.7z']
    },
    multiple: false
  });

  const handleUpload = async (file: File) => {
    try {
      await dispatch(uploadDataset(file)).unwrap();
      message.success(`文件 ${file.name} 上传成功！`);
      dispatch(fetchDatasets());
    } catch (error) {
      message.error(`上传失败: ${error}`);
    }
  };

  const handleDelete = async (filename: string) => {
    try {
      await dispatch(deleteDataset(filename)).unwrap();
      message.success(`文件 ${filename} 删除成功！`);
      dispatch(fetchDatasets());
    } catch (error) {
      message.error(`删除失败: ${error}`);
    }
  };

  const handleImportLocal = async (values: { path: string; name: string }) => {
    setImporting(true);
    try {
      const res = await axios.post('/api/v1/datasets/import-local', {
        path: values.path.trim(),
        name: values.name.trim(),
      });
      message.success(`数据集 "${res.data.name}" 注册成功！共 ${res.data.available_epochs.length} 个 epoch`);
      form.resetFields();
      fetchLocalRegistry();
    } catch (e: any) {
      const detail = e?.response?.data?.detail || e.message || '导入失败';
      message.error(`导入失败: ${detail}`);
    } finally {
      setImporting(false);
    }
  };

  const formatFileSize = (bytes: number) => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  };

  const columns = [
    {
      title: '数据集名称',
      dataIndex: 'name',
      key: 'name',
      render: (name: string, record: any) => (
        <Space>
          <FileZipOutlined />
          {name || record.filename}
        </Space>
      ),
    },
    {
      title: '类型',
      dataIndex: 'task_type',
      key: 'task_type',
      render: (task_type: string) => {
        const typeMap: Record<string, { color: string; text: string }> = {
          'classification': { color: 'blue', text: '分类' },
          'detection': { color: 'green', text: '检测' },
          'archive': { color: 'orange', text: '压缩包' },
          'unknown': { color: 'default', text: '未知' }
        };
        const type = typeMap[task_type] || typeMap['unknown'];
        return <Tag color={type.color}>{type.text}</Tag>;
      },
    },
    {
      title: '可视化',
      key: 'visualizable',
      render: (_: any, record: any) => (
        <Space direction="vertical" size={0}>
          {record.visualizable ? (
            <Tag color="green" icon={<CheckCircleOutlined />}>可视化</Tag>
          ) : (
            <Tag color="red" icon={<ExclamationCircleOutlined />}>不可视化</Tag>
          )}
          <Text type="secondary" style={{ fontSize: 12 }}>
            {record.visualization_reason || 'unknown'}
          </Text>
        </Space>
      ),
    },
    {
      title: 'Epochs',
      dataIndex: 'epochs',
      key: 'epochs',
      render: (epochs: number) => epochs > 0 ? epochs : '-',
    },
    {
      title: '文件大小',
      dataIndex: 'size',
      key: 'size',
      render: (size: number) => formatFileSize(size),
    },
    {
      title: '修改时间',
      dataIndex: 'modified',
      key: 'modified',
      render: (modified: number) => new Date(modified * 1000).toLocaleString(),
    },
    {
      title: '操作',
      key: 'actions',
      render: (_: any, record: any) => (
        <Space>
          {record.task_type === 'archive' && (
            <Popconfirm
              title="确定要删除这个文件吗？"
              onConfirm={() => handleDelete(record.filename || record.name)}
              okText="确定"
              cancelText="取消"
            >
              <Button type="text" danger icon={<DeleteOutlined />} size="small">删除</Button>
            </Popconfirm>
          )}
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 24 }}>
        <Title level={2}>数据集管理</Title>
        <Paragraph>
          管理训练数据集。支持两种方式：上传压缩包，或直接注册服务器/本地已有的数据目录。
        </Paragraph>
      </div>

      {/* ── 导入本地数据目录 ── */}
      <Card
        title={<Space><FolderOpenOutlined />导入本地数据目录</Space>}
        style={{ marginBottom: 24 }}
      >
        <Paragraph type="secondary">
          如果你已经从服务器下载了训练结果（如 <Text code>training_fmnist</Text>），
          填写其在本机的绝对路径即可直接在可视化页面查看，无需重新上传。
        </Paragraph>
        <Form form={form} layout="inline" onFinish={handleImportLocal}>
          <Form.Item
            name="path"
            label="数据目录路径"
            rules={[{ required: true, message: '请输入绝对路径' }]}
            style={{ flex: 1, minWidth: 320 }}
          >
            <Input
              placeholder="例：D:\downloads\training_fmnist 或 /home/user/training_fmnist"
              prefix={<FolderOpenOutlined />}
            />
          </Form.Item>
          <Form.Item
            name="name"
            label="显示名称"
            rules={[{ required: true, message: '请输入名称' }]}
          >
            <Input placeholder="例：fmnist_50epochs" style={{ width: 180 }} />
          </Form.Item>
          <Form.Item>
            <Button
              type="primary"
              htmlType="submit"
              icon={<PlusOutlined />}
              loading={importing}
            >
              注册
            </Button>
          </Form.Item>
        </Form>

        {/* 已注册的本地数据集 */}
        {localDatasets.length > 0 && (
          <>
            <Divider orientation="left">已注册的本地数据集</Divider>
            <List
              loading={loadingLocal}
              dataSource={localDatasets}
              renderItem={(item) => (
                <List.Item
                  actions={[
                    <Button
                      type="link"
                      icon={<CheckCircleOutlined />}
                      onClick={() => navigate(`/visualization?dataset=${item.name}`)}
                    >
                      查看可视化
                    </Button>
                  ]}
                >
                  <List.Item.Meta
                    avatar={<Badge status="success" />}
                    title={
                      <Space>
                        <Text strong>{item.name}</Text>
                        <Tag color="blue">{item.dataset || item.task_type}</Tag>
                        <Tag color="green">{item.available_epochs.length} epochs</Tag>
                      </Space>
                    }
                    description={
                      <Text type="secondary" style={{ fontSize: 12 }}>
                        {item.path}
                        {item.classes.length > 0 && (
                          <span style={{ marginLeft: 8 }}>
                            类别: {item.classes.slice(0, 5).join(', ')}{item.classes.length > 5 ? '...' : ''}
                          </span>
                        )}
                      </Text>
                    }
                  />
                </List.Item>
              )}
            />
          </>
        )}
      </Card>

      {/* ── 上传压缩包 ── */}
      <Card
        title={<Space><CloudUploadOutlined />上传数据集压缩包（可选）</Space>}
        style={{ marginBottom: 24 }}
      >
        <Paragraph type="secondary">
          如果数据在远程服务器，可先下载压缩包再上传。支持 ZIP、TAR、TAR.GZ、7Z 格式。
        </Paragraph>
        <div
          {...getRootProps()}
          style={{
            border: `2px dashed ${isDragActive ? '#1890ff' : '#d9d9d9'}`,
            borderRadius: 8,
            padding: '32px 16px',
            textAlign: 'center',
            cursor: 'pointer',
            background: isDragActive ? '#e6f7ff' : '#fafafa',
            marginBottom: 16,
            transition: 'all 0.3s',
          }}
        >
          <input {...getInputProps()} />
          <InboxOutlined style={{ fontSize: 48, color: '#1890ff' }} />
          <p style={{ marginTop: 8, fontSize: 16 }}>
            {isDragActive ? '释放文件以上传' : '点击或拖拽文件到此区域上传'}
          </p>
          <p style={{ color: '#999' }}>支持 ZIP、TAR、TAR.GZ、7Z</p>
        </div>

        {uploading && (
          <Progress
            percent={uploadProgress}
            status={uploadProgress === 100 ? 'success' : 'active'}
            strokeColor={{ '0%': '#108ee9', '100%': '#87d068' }}
            style={{ marginBottom: 16 }}
          />
        )}
      </Card>

      {/* ── 已扫描到的数据集 ── */}
      <Card title="项目目录中的数据集">
        <Table
          columns={columns}
          dataSource={datasets}
          rowKey={(record) => record.name || record.filename || record.path || 'unknown'}
          loading={loading}
          pagination={{ pageSize: 10, showSizeChanger: true }}
          locale={{ emptyText: '暂无数据集。' }}
        />
      </Card>
    </div>
  );
};

export default UploadPage;
