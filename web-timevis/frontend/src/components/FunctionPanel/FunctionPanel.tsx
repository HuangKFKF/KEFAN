/**
 * FunctionPanel - Main component for recommendation and anomaly detection
 */
import React, { useState } from 'react';
import { Tabs } from 'antd';
import { useAppSelector } from '../../hooks/redux';
import ActiveLearningTab from './ActiveLearningTab';
import AnomalyDetectionTab from './AnomalyDetectionTab';
import './FunctionPanel.css';

const { TabPane } = Tabs;

interface FunctionPanelProps {
  taskId: string;
  currentEpoch: number;
}

const FunctionPanel: React.FC<FunctionPanelProps> = ({
  taskId,
  currentEpoch
}) => {
  const [activeTab, setActiveTab] = useState<'al' | 'anomaly'>('al');
  const { loading } = useAppSelector(state => state.recommendation);

  return (
    <div className="function-panel-overlay">
      <Tabs 
        activeKey={activeTab} 
        onChange={(key) => setActiveTab(key as 'al' | 'anomaly')}
        size="small"
        tabBarStyle={{ marginBottom: 8 }}
      >
        <TabPane tab="Active Learning" key="al">
          <ActiveLearningTab
            taskId={taskId}
            currentEpoch={currentEpoch}
            disabled={loading}
            compact={false}
          />
        </TabPane>
        <TabPane tab="Anomaly Detection" key="anomaly">
          <AnomalyDetectionTab
            taskId={taskId}
            currentEpoch={currentEpoch}
            disabled={loading}
            compact={false}
          />
        </TabPane>
      </Tabs>
    </div>
  );
};

export default FunctionPanel;
