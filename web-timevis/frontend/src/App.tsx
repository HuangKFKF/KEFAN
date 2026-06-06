import React, { useState } from 'react';
import { Routes, Route } from 'react-router-dom';
import { Layout, Menu, Typography, Space } from 'antd';
import {
  HomeOutlined,
  CloudUploadOutlined,
  ExperimentOutlined,
  BarChartOutlined,
  SettingOutlined
} from '@ant-design/icons';

import HomePage from './pages/HomePage';
import UploadPage from './pages/UploadPage';
import TrainingPage from './pages/TrainingPage';
import VisualizationPageNew from './pages/VisualizationPageNew';
import SettingsPage from './pages/SettingsPage';

// Import WebSocket service to initialize connection
import './services/websocketService';

const { Header, Sider, Content } = Layout;
const { Title } = Typography;

const App: React.FC = () => {
  const [collapsed, setCollapsed] = React.useState(false);

  const menuItems = [
    {
      key: '/',
      icon: <HomeOutlined />,
      label: '首页',
    },
    {
      key: '/upload',
      icon: <CloudUploadOutlined />,
      label: '数据上传',
    },
    {
      key: '/training',
      icon: <ExperimentOutlined />,
      label: '训练任务',
    },
    {
      key: '/visualization',
      icon: <BarChartOutlined />,
      label: '可视化',
    },
    {
      key: '/settings',
      icon: <SettingOutlined />,
      label: '设置',
    },
  ];

  return (
    <div className="app-container">
      <Layout className="main-layout">
        <Header style={{ 
          background: '#fff', 
          padding: '0 24px',
          boxShadow: '0 2px 8px rgba(0,0,0,0.1)',
          zIndex: 1000
        }}>
          <Space align="center" style={{ height: '100%' }}>
            <Title level={3} style={{ margin: 0, color: '#1890ff' }}>
              Time-Travelling Visualization Platform
            </Title>
            <span style={{ color: '#666', fontSize: '14px' }}>
              时间旅行可视化平台
            </span>
          </Space>
        </Header>
        
        <Layout>
          <Sider
            collapsible
            collapsed={collapsed}
            onCollapse={setCollapsed}
            style={{
              background: '#fff',
              boxShadow: '2px 0 8px rgba(0,0,0,0.1)'
            }}
          >
            <Menu
              mode="inline"
              defaultSelectedKeys={['/']}
              items={menuItems}
              style={{ height: '100%', borderRight: 0 }}
              onClick={({ key }) => {
                window.location.href = key;
              }}
            />
          </Sider>
          
          <Content className="content-area">
            <Routes>
              <Route path="/" element={<HomePage />} />
              <Route path="/upload" element={<UploadPage />} />
              <Route path="/training" element={<TrainingPage />} />
              <Route path="/visualization" element={<VisualizationPageNew />} />
              <Route path="/settings" element={<SettingsPage />} />
            </Routes>
          </Content>
        </Layout>
      </Layout>
    </div>
  );
};

export default App;