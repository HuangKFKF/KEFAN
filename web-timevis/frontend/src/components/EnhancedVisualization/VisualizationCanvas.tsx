/**
 * VisualizationCanvas - Enhanced visualization with recommendation highlighting
 */
import React, { useMemo, useCallback } from 'react';
import Plot from 'react-plotly.js';
import { useAppSelector } from '../../hooks/redux';
import {
  selectSuggestedIndices,
  selectAcceptedIndices,
  selectRejectedIndices,
  selectAnomalyIndices,
  selectCleanIndices
} from '../../store/slices/recommendationSlice';

interface VisualizationCanvasProps {
  embedding: number[][];
  labels: number[];
  predictions?: number[];
  onPointClick?: (index: number) => void;
  onPointHover?: (index: number | null, event?: any) => void;
  width?: number;
  height?: number;
}

interface PointStyle {
  color: string;
  size: number;
  symbol: string;
  line?: {
    color: string;
    width: number;
  };
}

const VisualizationCanvas: React.FC<VisualizationCanvasProps> = ({
  embedding,
  labels,
  predictions,
  onPointClick,
  onPointHover,
  width,
  height
}) => {
  const [containerSize, setContainerSize] = React.useState({ width: 800, height: 600 });
  const containerRef = React.useRef<HTMLDivElement>(null);

  // Get recommendation state
  const suggestedIndices = useAppSelector(selectSuggestedIndices);
  const acceptedIndices = useAppSelector(selectAcceptedIndices);
  const rejectedIndices = useAppSelector(selectRejectedIndices);
  const anomalyIndices = useAppSelector(selectAnomalyIndices);
  const cleanIndices = useAppSelector(selectCleanIndices);

  // Auto-resize to fit container
  React.useEffect(() => {
    if (!width || !height) {
      const updateSize = () => {
        if (containerRef.current) {
          const rect = containerRef.current.getBoundingClientRect();
          setContainerSize({
            width: rect.width || 800,
            height: rect.height || 600
          });
        }
      };

      updateSize();
      window.addEventListener('resize', updateSize);
      return () => window.removeEventListener('resize', updateSize);
    }
  }, [width, height]);

  // Create sets for fast lookup
  const suggestedSet = useMemo(() => new Set(suggestedIndices), [suggestedIndices]);
  const acceptedSet = useMemo(() => new Set(acceptedIndices), [acceptedIndices]);
  const rejectedSet = useMemo(() => new Set(rejectedIndices), [rejectedIndices]);
  const anomalySet = useMemo(() => new Set(anomalyIndices), [anomalyIndices]);
  const cleanSet = useMemo(() => new Set(cleanIndices), [cleanIndices]);

  /**
   * Get point style based on recommendation/feedback status
   */
  const getPointStyle = useCallback((index: number, label: number): PointStyle => {
    // Priority: accepted > rejected > suggested > anomaly > clean > normal
    
    if (acceptedSet.has(index)) {
      return {
        color: '#52c41a', // green
        size: 10,
        symbol: 'circle',
        line: {
          color: '#237804', // dark green
          width: 2
        }
      };
    }
    
    if (rejectedSet.has(index)) {
      return {
        color: '#ff4d4f', // red
        size: 10,
        symbol: 'circle',
        line: {
          color: '#a8071a', // dark red
          width: 2
        }
      };
    }
    
    if (suggestedSet.has(index)) {
      return {
        color: '#fa8c16', // orange
        size: 12,
        symbol: 'star',
        line: {
          color: '#d46b08', // dark orange
          width: 2
        }
      };
    }
    
    if (anomalySet.has(index)) {
      return {
        color: '#f5222d', // red
        size: 10,
        symbol: 'diamond',
        line: {
          color: '#820014', // dark red
          width: 2
        }
      };
    }
    
    if (cleanSet.has(index)) {
      return {
        color: '#52c41a', // green
        size: 8,
        symbol: 'square',
        line: {
          color: '#237804', // dark green
          width: 1
        }
      };
    }
    
    // Normal point - color by label
    const colors = [
      '#1890ff', '#52c41a', '#fa8c16', '#eb2f96', '#722ed1',
      '#13c2c2', '#faad14', '#a0d911', '#2f54eb', '#f5222d'
    ];
    
    return {
      color: colors[label % colors.length],
      size: 5,
      symbol: 'circle'
    };
  }, [acceptedSet, rejectedSet, suggestedSet, anomalySet, cleanSet]);

  /**
   * Prepare plot data grouped by style
   */
  const plotData = useMemo(() => {
    if (!embedding || embedding.length === 0) {
      return [];
    }

    // Group points by their style
    const styleGroups: Map<string, {
      indices: number[];
      x: number[];
      y: number[];
      style: PointStyle;
      labels: number[];
      predictions: number[];
    }> = new Map();

    embedding.forEach((point, index) => {
      const label = labels[index] || 0;
      const style = getPointStyle(index, label);
      const styleKey = JSON.stringify(style);

      if (!styleGroups.has(styleKey)) {
        styleGroups.set(styleKey, {
          indices: [],
          x: [],
          y: [],
          style,
          labels: [],
          predictions: []
        });
      }

      const group = styleGroups.get(styleKey)!;
      group.indices.push(index);
      group.x.push(point[0]);
      group.y.push(point[1]);
      group.labels.push(label);
      group.predictions.push(predictions?.[index] ?? label);
    });

    // Convert to Plotly format
    return Array.from(styleGroups.values()).map((group, groupIndex) => {
      const { x, y, style, indices, labels: groupLabels, predictions: groupPreds } = group;
      
      // Create hover text
      const hoverText = indices.map((idx, i) => {
        const parts = [`Index: ${idx}`, `Label: ${groupLabels[i]}`];
        if (predictions) {
          parts.push(`Prediction: ${groupPreds[i]}`);
        }
        if (acceptedSet.has(idx)) parts.push('Status: Accepted');
        if (rejectedSet.has(idx)) parts.push('Status: Rejected');
        if (suggestedSet.has(idx)) parts.push('Status: Recommended');
        if (anomalySet.has(idx)) parts.push('Status: Anomaly');
        if (cleanSet.has(idx)) parts.push('Status: Clean');
        return parts.join('<br>');
      });

      return {
        x,
        y,
        mode: 'markers' as const,
        type: 'scatter' as const,
        name: `Group ${groupIndex}`,
        marker: {
          color: style.color,
          size: style.size,
          symbol: style.symbol,
          line: style.line
        },
        hoverinfo: 'text' as const,
        hovertext: hoverText,
        showlegend: false,
        customdata: indices
      };
    });
  }, [embedding, labels, predictions, getPointStyle, acceptedSet, rejectedSet, suggestedSet, anomalySet, cleanSet]);

  /**
   * Handle point click
   */
  const handleClick = useCallback((event: any) => {
    if (!onPointClick || !event.points || event.points.length === 0) {
      return;
    }
    
    const point = event.points[0];
    const index = point.customdata;
    if (typeof index === 'number') {
      onPointClick(index);
    }
  }, [onPointClick]);

  /**
   * Handle point hover
   */
  const handleHover = useCallback((event: any) => {
    if (!onPointHover || !event.points || event.points.length === 0) {
      return;
    }
    
    const point = event.points[0];
    const index = point.customdata;
    if (typeof index === 'number') {
      onPointHover(index, event);
    }
  }, [onPointHover]);

  /**
   * Handle unhover
   */
  const handleUnhover = useCallback(() => {
    if (onPointHover) {
      onPointHover(null);
    }
  }, [onPointHover]);

  return (
    <div ref={containerRef} style={{ width: '100%', height: '100%' }}>
      <Plot
        data={plotData}
        layout={{
          width: width || containerSize.width,
          height: height || containerSize.height,
          hovermode: 'closest',
          xaxis: { 
            title: 'Dimension 1',
            zeroline: false
          },
          yaxis: { 
            title: 'Dimension 2',
            zeroline: false
          },
          margin: { l: 50, r: 50, t: 50, b: 50 },
          showlegend: false,
          dragmode: 'pan'
        }}
        config={{
          displayModeBar: true,
          modeBarButtonsToRemove: ['lasso2d', 'select2d'],
          displaylogo: false,
          responsive: true
        }}
        onClick={handleClick}
        onHover={handleHover}
        onUnhover={handleUnhover}
        style={{ width: '100%', height: '100%' }}
      />
    </div>
  );
};

export default VisualizationCanvas;
