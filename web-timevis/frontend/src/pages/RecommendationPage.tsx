/**
 * RecommendationPage - Redesigned layout with top toolbar and right panel
 */
import React, { useState, useEffect } from 'react';
import { Layout, Card, Button, Space, Modal, Drawer } from 'antd';
import { ReloadOutlined, MenuFoldOutlined, MenuUnfoldOutlined } from '@ant-design/icons';
import { useAppDispatch, useAppSelector } from '../hooks/redux';
import { clearRecommendations, clearFeedback, clearAnomalies } from '../store/slices/recommendationSlice';

// Components
import FunctionPanel from '../components/FunctionPanel';
import QueryResultsPanel from '../components/QueryResultsPanel';
import { VisualizationCanvas } from '../components/EnhancedVisualization';
import { InspectorPanel } from '../components/EnhancedInspector';
import ErrorBoundary from '../components/ErrorBoundary';
import LoadingOverlay from '../components/LoadingOverlay';

// Styles
import './RecommendationPage.css';

const { Content } = Layout;

interface RecommendationPageProps {
  taskId: string;
  currentEpoch: number;
  embedding?: number[][];
  labels?: number[];
  predictions?: number[];
  confidences?: number[];
}

const RecommendationPage: React.FC<RecommendationPageProps> = ({
  taskId,
  currentEpoch,
  embedding = [],
  labels = [],
  predictions = [],
  confidences = []
}) => {
  const dispatch = useAppDispatch();
  const [selectedIndex, setSelectedIndex] = useState<number | null>(null);
  const [hoveredIndex, setHoveredIndex] = useState<number | null>(null);
  const [hoverPosition, setHoverPosition] = useState<{ x: number; y: number } | null>(null);
  const { loading } = useAppSelector(state => state.recommendation);

  // Clear state on unmount
  useEffect(() => {
    return () => {
      dispatch(clearRecommendations());
      dispatch(clearFeedback());
      dispatch(clearAnomalies());
    };
  }, [dispatch]);

  const handleReset = () => {
    dispatch(clearRecommendations());
    dispatch(clearFeedback());
    dispatch(clearAnomalies());
    setSelectedIndex(null);
    setHoveredIndex(null);
  };

  const handlePointClick = (index: number) => {
    setSelectedIndex(index);
  };

  const handlePointHover = (index: number | null, event?: any) => {
    setHoveredIndex(index);
    if (index !== null && event) {
      // Get mouse position for tooltip
      const rect = event.target.getBoundingClientRect?.();
      if (rect) {
        setHoverPosition({
          x: event.clientX || rect.left,
          y: event.clientY || rect.top
        });
      }
    } else {
      setHoverPosition(null);
    }
  };

  const handleShowSelection = () => {
    // Scroll to visualization or highlight selected samples
    console.log('Show selection in visualization');
  };

  return (
    <ErrorBoundary>
      <Layout className="recommendation-page-redesign">
        {/* Main Layout */}
        <Layout className="main-layout">
          {/* Visualization Area */}
          <Content className="visualization-area">
            {/* DeepDebugger Controls - Top Left */}
            <div className="deepdebugger-controls">
              <Card size="small" className="controls-card">
                <FunctionPanel
                  taskId={taskId}
                  currentEpoch={currentEpoch}
                />
              </Card>
            </div>

            {/* Reset Button - Top Right */}
            <div className="reset-button">
              <Button 
                icon={<ReloadOutlined />} 
                onClick={handleReset}
                size="small"
              >
                Reset
              </Button>
            </div>

            {/* Visualization Canvas */}
            <LoadingOverlay loading={loading} tip="Processing...">
              {embedding.length > 0 ? (
                <VisualizationCanvas
                  embedding={embedding}
                  labels={labels}
                  predictions={predictions}
                  onPointClick={handlePointClick}
                  onPointHover={handlePointHover}
                  width={undefined}
                  height={undefined}
                />
              ) : (
                <div className="empty-visualization">
                  No embedding data available
                </div>
              )}
            </LoadingOverlay>

            {/* Hover Tooltip */}
            {hoveredIndex !== null && hoverPosition && (
              <div 
                className="hover-tooltip"
                style={{
                  left: hoverPosition.x + 10,
                  top: hoverPosition.y + 10
                }}
              >
                <InspectorPanel
                  selectedIndex={hoveredIndex}
                  taskId={taskId}
                  labels={labels}
                  predictions={predictions}
                  confidences={confidences}
                />
              </div>
            )}
          </Content>

          {/* Right Panel - Recommendations */}
          <div className="right-panel">
            <QueryResultsPanel
              taskId={taskId}
              currentEpoch={currentEpoch}
              onShowSelection={handleShowSelection}
            />
          </div>
        </Layout>
      </Layout>
    </ErrorBoundary>
  );
};

export default RecommendationPage;
