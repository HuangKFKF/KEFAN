import React from 'react';
import { Tag } from 'antd';
import { AppstoreOutlined, BorderOutlined } from '@ant-design/icons';
import type { TaskTypeIndicatorProps } from '../types/detection';

const TaskTypeIndicator: React.FC<TaskTypeIndicatorProps> = ({ 
  taskType, 
  size = 'default' 
}) => {
  const sizeMap = {
    small: { fontSize: '12px', padding: '0 4px' },
    default: { fontSize: '14px', padding: '2px 8px' },
    large: { fontSize: '16px', padding: '4px 12px' }
  };

  const style = sizeMap[size];

  if (taskType === 'detection') {
    return (
      <Tag 
        icon={<BorderOutlined />} 
        color="blue"
        style={style}
      >
        Detection
      </Tag>
    );
  }

  return (
    <Tag 
      icon={<AppstoreOutlined />} 
      color="green"
      style={style}
    >
      Classification
    </Tag>
  );
};

export default TaskTypeIndicator;
