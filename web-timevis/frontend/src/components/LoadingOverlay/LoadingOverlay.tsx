/**
 * LoadingOverlay - Full screen loading indicator
 */
import React from 'react';
import { Spin } from 'antd';
import './LoadingOverlay.css';

interface LoadingOverlayProps {
  loading: boolean;
  tip?: string;
  children?: React.ReactNode;
}

const LoadingOverlay: React.FC<LoadingOverlayProps> = ({
  loading,
  tip = 'Loading...',
  children
}) => {
  if (!loading) {
    return <>{children}</>;
  }

  return (
    <div className="loading-overlay-container">
      {children}
      <div className="loading-overlay">
        <Spin size="large" tip={tip} />
      </div>
    </div>
  );
};

export default LoadingOverlay;
