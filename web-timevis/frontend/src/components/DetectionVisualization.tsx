import React, { useState, useCallback, useMemo } from 'react';
import { Card, Slider, Typography, Descriptions, Image, Space, Tag } from 'antd';
import type { DetectionVisualizationProps, DetectionInstance } from '../types/detection';

const { Text } = Typography;

const DetectionVisualization: React.FC<DetectionVisualizationProps> = ({
  data,
  onInstanceSelect
}) => {
  const [scoreThreshold, setScoreThreshold] = useState(0.5);
  const [selectedInstance, setSelectedInstance] = useState<DetectionInstance | null>(null);

  // Filter instances by confidence threshold
  const filteredInstances = useMemo(() => {
    if (!data.bounding_boxes || !data.detection_scores) return [];

    return data.embedding_2d
      .map((emb, idx) => ({
        index: idx,
        embedding: emb as [number, number],
        bbox: data.bounding_boxes![idx] as [number, number, number, number],
        label: data.labels[idx],
        score: data.detection_scores![idx],
        image_id: data.image_ids![idx],
        color: data.label_colors[idx] as [number, number, number]
      }))
      .filter(inst => inst.score >= scoreThreshold);
  }, [data, scoreThreshold]);

  // Group instances by class for statistics
  const classStats = useMemo(() => {
    const stats = new Map<string, number>();
    filteredInstances.forEach(inst => {
      stats.set(inst.label, (stats.get(inst.label) || 0) + 1);
    });
    return Array.from(stats.entries())
      .sort((a, b) => b[1] - a[1])
      .slice(0, 10); // Top 10 classes
  }, [filteredInstances]);

  const handleInstanceClick = useCallback((instance: DetectionInstance) => {
    setSelectedInstance(instance);
    onInstanceSelect?.(instance);
  }, [onInstanceSelect]);

  return (
    <div style={{ padding: '16px' }}>
      {/* Statistics Panel */}
      <Card size="small" style={{ marginBottom: '16px' }}>
        <Space direction="vertical" style={{ width: '100%' }}>
          <div>
            <Text strong>Total Instances: </Text>
            <Text>{data.num_instances || 0}</Text>
            <Text type="secondary" style={{ marginLeft: '16px' }}>
              Filtered: {filteredInstances.length}
            </Text>
          </div>

          {/* Confidence Threshold Slider */}
          <div>
            <Text strong>Confidence Threshold: {scoreThreshold.toFixed(2)}</Text>
            <Slider
              min={0}
              max={1}
              step={0.05}
              value={scoreThreshold}
              onChange={setScoreThreshold}
              marks={{
                0: '0.0',
                0.5: '0.5',
                1: '1.0'
              }}
            />
          </div>

          {/* Top Classes */}
          {classStats.length > 0 && (
            <div>
              <Text strong>Top Classes:</Text>
              <div style={{ marginTop: '8px' }}>
                <Space wrap>
                  {classStats.map(([className, count]) => (
                    <Tag key={className} color="blue">
                      {className}: {count}
                    </Tag>
                  ))}
                </Space>
              </div>
            </div>
          )}
        </Space>
      </Card>

      {/* Selected Instance Details */}
      {selectedInstance && (
        <Card 
          title="Selected Instance" 
          size="small"
          extra={
            <Tag color={selectedInstance.score > 0.8 ? 'green' : 'orange'}>
              Score: {selectedInstance.score.toFixed(3)}
            </Tag>
          }
        >
          <Descriptions column={1} size="small" bordered>
            <Descriptions.Item label="Index">
              <Text code>{selectedInstance.index}</Text>
            </Descriptions.Item>
            <Descriptions.Item label="Class">
              <Tag 
                color={`rgb(${selectedInstance.color.join(',')})`}
                style={{ color: '#fff' }}
              >
                {selectedInstance.label}
              </Tag>
            </Descriptions.Item>
            <Descriptions.Item label="Bounding Box">
              <Text code>
                [{selectedInstance.bbox.map(v => v.toFixed(1)).join(', ')}]
              </Text>
            </Descriptions.Item>
            <Descriptions.Item label="Image ID">
              <Text>{selectedInstance.image_id}</Text>
            </Descriptions.Item>
            <Descriptions.Item label="Embedding">
              <Text code>
                [{selectedInstance.embedding.map(v => v.toFixed(3)).join(', ')}]
              </Text>
            </Descriptions.Item>
          </Descriptions>
        </Card>
      )}
    </div>
  );
};

export default DetectionVisualization;
