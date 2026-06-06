import React from 'react';
import { 
  Card, 
  Form, 
  Switch, 
  InputNumber, 
  Select, 
  Button, 
  Space, 
  Typography, 
  Divider,
  Row,
  Col,
  message,
  Alert
} from 'antd';
import { 
  SettingOutlined,
  SaveOutlined,
  ReloadOutlined,
  InfoCircleOutlined
} from '@ant-design/icons';

const { Title, Paragraph } = Typography;
const { Option } = Select;

const SettingsPage: React.FC = () => {
  const [form] = Form.useForm();

  const handleSave = (values: any) => {
    console.log('Settings saved:', values);
    message.success('设置已保存');
  };

  const handleReset = () => {
    form.resetFields();
    message.info('设置已重置为默认值');
  };

  return (
    <div>
      <div style={{ marginBottom: 24 }}>
        <Title level={2}>系统设置</Title>
        <Paragraph>
          配置系统参数和用户偏好设置。
        </Paragraph>
      </div>

      <Row gutter={16}>
        <Col xs={24} lg={16}>
          <Form
            form={form}
            layout="vertical"
            onFinish={handleSave}
            initialValues={{
              autoRefresh: true,
              refreshInterval: 5000,
              maxTasks: 10,
              defaultTrainingMode: 'proxy',
              enableNotifications: true,
              playbackSpeed: 1000,
              pointSize: 4,
              colorScheme: 'viridis',
              showTrajectory: true,
              enableGPU: false,
              logLevel: 'INFO'
            }}
          >
            {/* General Settings */}
            <Card title="常规设置" style={{ marginBottom: 16 }}>
              <Row gutter={16}>
                <Col xs={24} sm={12}>
                  <Form.Item
                    name="autoRefresh"
                    label="自动刷新"
                    valuePropName="checked"
                  >
                    <Switch />
                  </Form.Item>
                </Col>
                <Col xs={24} sm={12}>
                  <Form.Item
                    name="refreshInterval"
                    label="刷新间隔 (毫秒)"
                  >
                    <InputNumber
                      min={1000}
                      max={60000}
                      step={1000}
                      style={{ width: '100%' }}
                    />
                  </Form.Item>
                </Col>
              </Row>

              <Row gutter={16}>
                <Col xs={24} sm={12}>
                  <Form.Item
                    name="maxTasks"
                    label="最大任务数"
                  >
                    <InputNumber
                      min={1}
                      max={100}
                      style={{ width: '100%' }}
                    />
                  </Form.Item>
                </Col>
                <Col xs={24} sm={12}>
                  <Form.Item
                    name="defaultTrainingMode"
                    label="默认训练模式"
                  >
                    <Select>
                      <Option value="proxy">Proxy模式</Option>
                      <Option value="active_learning">Active Learning模式</Option>
                    </Select>
                  </Form.Item>
                </Col>
              </Row>

              <Form.Item
                name="enableNotifications"
                label="启用通知"
                valuePropName="checked"
              >
                <Switch />
              </Form.Item>
            </Card>

            {/* Visualization Settings */}
            <Card title="可视化设置" style={{ marginBottom: 16 }}>
              <Row gutter={16}>
                <Col xs={24} sm={12}>
                  <Form.Item
                    name="playbackSpeed"
                    label="默认播放速度 (毫秒)"
                  >
                    <InputNumber
                      min={100}
                      max={5000}
                      step={100}
                      style={{ width: '100%' }}
                    />
                  </Form.Item>
                </Col>
                <Col xs={24} sm={12}>
                  <Form.Item
                    name="pointSize"
                    label="数据点大小"
                  >
                    <InputNumber
                      min={1}
                      max={10}
                      step={0.5}
                      style={{ width: '100%' }}
                    />
                  </Form.Item>
                </Col>
              </Row>

              <Row gutter={16}>
                <Col xs={24} sm={12}>
                  <Form.Item
                    name="colorScheme"
                    label="颜色方案"
                  >
                    <Select>
                      <Option value="viridis">Viridis</Option>
                      <Option value="plasma">Plasma</Option>
                      <Option value="inferno">Inferno</Option>
                      <Option value="magma">Magma</Option>
                    </Select>
                  </Form.Item>
                </Col>
                <Col xs={24} sm={12}>
                  <Form.Item
                    name="showTrajectory"
                    label="显示轨迹"
                    valuePropName="checked"
                  >
                    <Switch />
                  </Form.Item>
                </Col>
              </Row>
            </Card>

            {/* System Settings */}
            <Card title="系统设置" style={{ marginBottom: 16 }}>
              <Alert
                message="GPU设置"
                description="启用GPU加速需要系统支持CUDA。请确保已正确安装GPU驱动和CUDA环境。"
                type="info"
                icon={<InfoCircleOutlined />}
                style={{ marginBottom: 16 }}
              />

              <Row gutter={16}>
                <Col xs={24} sm={12}>
                  <Form.Item
                    name="enableGPU"
                    label="启用GPU加速"
                    valuePropName="checked"
                  >
                    <Switch />
                  </Form.Item>
                </Col>
                <Col xs={24} sm={12}>
                  <Form.Item
                    name="logLevel"
                    label="日志级别"
                  >
                    <Select>
                      <Option value="DEBUG">DEBUG</Option>
                      <Option value="INFO">INFO</Option>
                      <Option value="WARNING">WARNING</Option>
                      <Option value="ERROR">ERROR</Option>
                    </Select>
                  </Form.Item>
                </Col>
              </Row>
            </Card>

            {/* Action Buttons */}
            <Card>
              <Space>
                <Button
                  type="primary"
                  icon={<SaveOutlined />}
                  htmlType="submit"
                >
                  保存设置
                </Button>
                <Button
                  icon={<ReloadOutlined />}
                  onClick={handleReset}
                >
                  重置为默认值
                </Button>
              </Space>
            </Card>
          </Form>
        </Col>

        <Col xs={24} lg={8}>
          {/* System Information */}
          <Card title="系统信息" style={{ marginBottom: 16 }}>
            <div style={{ fontSize: '14px' }}>
              <div style={{ marginBottom: 8 }}>
                <strong>平台版本:</strong> v1.0.0
              </div>
              <div style={{ marginBottom: 8 }}>
                <strong>API版本:</strong> v1
              </div>
              <div style={{ marginBottom: 8 }}>
                <strong>前端框架:</strong> React 18.2.0
              </div>
              <div style={{ marginBottom: 8 }}>
                <strong>后端框架:</strong> FastAPI 0.104.1
              </div>
              <div style={{ marginBottom: 8 }}>
                <strong>数据库:</strong> SQLite (开发模式)
              </div>
            </div>
          </Card>

          {/* Help Information */}
          <Card title="帮助信息">
            <div style={{ fontSize: '14px', lineHeight: '1.6' }}>
              <div style={{ marginBottom: 12 }}>
                <strong>使用流程:</strong>
              </div>
              <ol style={{ paddingLeft: 20, margin: 0 }}>
                <li>上传训练数据集</li>
                <li>创建训练任务</li>
                <li>监控训练进度</li>
                <li>查看可视化结果</li>
              </ol>
              
              <Divider />
              
              <div style={{ marginBottom: 8 }}>
                <strong>支持的文件格式:</strong>
              </div>
              <div style={{ color: '#666' }}>
                ZIP, TAR, TAR.GZ, 7Z
              </div>
              
              <Divider />
              
              <div style={{ marginBottom: 8 }}>
                <strong>训练模式:</strong>
              </div>
              <div style={{ color: '#666' }}>
                • Proxy模式: 基于代理的可视化<br/>
                • Active Learning: 主动学习模式
              </div>
            </div>
          </Card>
        </Col>
      </Row>
    </div>
  );
};

export default SettingsPage;