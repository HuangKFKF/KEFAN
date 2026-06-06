import React, { useEffect, useState, useCallback } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import { useSearchParams } from 'react-router-dom';
import { 
  Select, 
  Button, 
  Space, 
  Typography, 
  Slider,
  Spin,
  message,
  Checkbox,
  Image,
  Tooltip,
  Card,
  Statistic,
  Row,
  Col
} from 'antd';
import { 
  StepBackwardOutlined,
  StepForwardOutlined,
  HomeOutlined
} from '@ant-design/icons';
import Plot from 'react-plotly.js';
import axios from '../config/axios';

import { RootState, AppDispatch } from '../store/store';
import { fetchTrainingTasks } from '../store/slices/trainingSlice';
import { fetchDatasets } from '../store/slices/datasetSlice';
import FunctionPanel from '../components/FunctionPanel/FunctionPanel';
import QueryResultsPanel from '../components/QueryResultsPanel/QueryResultsPanel';
import TaskTypeIndicator from '../components/TaskTypeIndicator';
import type { VisualizationData } from '../types/detection';

const { Title, Text } = Typography;
const { Option } = Select;

// å®Œå…¨å¤åˆ» TensorBoard Projector çš„å¸ƒå±€
const VisualizationPageNew: React.FC = () => {
  const dispatch = useDispatch<AppDispatch>();
  const [searchParams] = useSearchParams();
  
  // Redux state
  const { tasks } = useSelector((state: RootState) => state.training);
  const { datasets } = useSelector((state: RootState) => state.dataset);
  
  // Local state
  const [currentTaskId, setCurrentTaskId] = useState<string | null>(null);
  const [currentEpoch, setCurrentEpoch] = useState<number>(1);
  const [availableEpochs, setAvailableEpochs] = useState<number[]>([]);
  const [loading, setLoading] = useState(false);
  const [visualizationData, setVisualizationData] = useState<VisualizationData | null>(null);
  const [coreMetrics, setCoreMetrics] = useState<Record<string, any> | null>(null);
  const [hoveredPoint, setHoveredPoint] = useState<any>(null);
  const [hoverPosition, setHoverPosition] = useState<{ x: number; y: number } | null>(null);
  const [hoveredSpriteImage, setHoveredSpriteImage] = useState<string | null>(null);
  const [loadingHoveredSprite, setLoadingHoveredSprite] = useState(false);
  const [selectedPoint, setSelectedPoint] = useState<any>(null);
  const [selectedSpriteImage, setSelectedSpriteImage] = useState<string | null>(null);
  const [loadingSelectedSprite, setLoadingSelectedSprite] = useState(false);
  
  // Display options - åŒ¹é…åŽŸç‰ˆçš„ checkbox
  const [showTraining, setShowTraining] = useState(true);
  const [showTesting, setShowTesting] = useState(true);
  const [showBackground] = useState(true); // èƒŒæ™¯å§‹ç»ˆæ˜¾ç¤º
  
  // Detection-specific state
  const [scoreThreshold] = useState(0.5);
  const flipBackgroundY = visualizationData?.background_flip_y ?? true;
  const [renderedBackgroundImage, setRenderedBackgroundImage] = useState<string | null>(null);

  useEffect(() => {
    dispatch(fetchTrainingTasks());
    dispatch(fetchDatasets());
  }, [dispatch]);

  useEffect(() => {
    let cancelled = false;
    const src = visualizationData?.background_image;
    if (!src) {
      setRenderedBackgroundImage(null);
      return;
    }
    const img = new window.Image();
    img.crossOrigin = 'anonymous';
    img.onload = () => {
      if (cancelled) return;
      const w = img.naturalWidth || img.width;
      const h = img.naturalHeight || img.height;
      if (!w || !h) {
        setRenderedBackgroundImage(src);
        return;
      }
      const canvas = document.createElement('canvas');
      canvas.width = w;
      canvas.height = h;
      const ctx = canvas.getContext('2d');
      if (!ctx) {
        setRenderedBackgroundImage(src);
        return;
      }
      if (flipBackgroundY) {
        ctx.translate(0, h);
        ctx.scale(1, -1);
        ctx.drawImage(img, 0, 0, w, h);
      } else {
        ctx.drawImage(img, 0, 0, w, h);
      }
      try {
        setRenderedBackgroundImage(canvas.toDataURL('image/png'));
      } catch {
        setRenderedBackgroundImage(src);
      }
    };
    img.onerror = () => {
      if (!cancelled) setRenderedBackgroundImage(src);
    };
    img.src = src;
    return () => {
      cancelled = true;
    };
  }, [visualizationData?.background_image, flipBackgroundY]);

  const isVisualizableDataset = (dataset: any) => {
    const name = dataset.name || dataset.filename || '';
    if (!name) return false;
    if (dataset.visualizable === false) return false;
    if (dataset.task_type === 'archive') return false;
    if (/\.(zip|tar|gz|tgz)$/i.test(name)) return false;
    return (dataset.epochs || 0) > 0 || (dataset.available_epochs || []).length > 0;
  };

  // Auto-load dataset from URL param ?dataset=xxx
  useEffect(() => {
    const datasetParam = searchParams.get('dataset');
    if (datasetParam && datasetParam !== currentTaskId) {
      handleTaskSelect(datasetParam);
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchParams]);

  // Fetch available epochs for a task/dataset
  const fetchAvailableEpochs = useCallback(async (taskId: string) => {
    try {
      const res = await axios.get(`/api/v1/visualization/${taskId}/available-epochs`);
      const epochs: number[] = res.data.available_epochs || [];
      setAvailableEpochs(epochs);
      return epochs;
    } catch {
      setAvailableEpochs([]);
      return [];
    }
  }, []);

  // Fetch core metrics for a task/dataset
  const fetchCoreMetrics = useCallback(async (taskId: string, epoch: number) => {
    try {
      const res = await axios.get(`/api/v1/visualization/${taskId}/core-metrics`, {
        params: { epoch }
      });
      setCoreMetrics(res.data.metrics || null);
    } catch {
      setCoreMetrics(null);
    }
  }, []);

  // Load visualization data for selected task and epoch
  const loadVisualizationData = useCallback(async (taskId: string, epoch: number) => {
    setLoading(true);
    try {
      const response = await axios.get(`/api/v1/visualization/${taskId}/epoch/${epoch}`);
      console.log('[Load Viz Data] Response:', response.data);
      console.log('[Load Viz Data] task_type:', response.data.task_type);
      setVisualizationData(response.data);
    } catch (error) {
      message.error('Failed to load visualization data');
      console.error(error);
    } finally {
      setLoading(false);
    }
  }, []);

  // Load sprite image for selected point
  const fetchPointImage = useCallback(async (taskId: string, pointIndex: number, imageId?: number) => {
    try {
      // For detection tasks, use image endpoint with image_id
      if (visualizationData?.task_type === 'detection' && imageId !== undefined) {
        const response = await axios.get(`/api/v1/visualization/${taskId}/image/${imageId}`, {
          params: {
            epoch: currentEpoch,
            instance_index: pointIndex,
            draw_boxes: true
          }
        });
        return response.data.image_url as string;
      } else {
        // For classification tasks, use sprite endpoint with point index
        const response = await axios.get(`/api/v1/visualization/${taskId}/sprite/${pointIndex}`);
        return response.data.imgUrl as string;
      }
    } catch (error) {
      console.error('Failed to load point image:', error);
      return null;
    }
  }, [visualizationData, currentEpoch]);

  // Handle task selection
  const handleTaskSelect = async (taskId: string) => {
    setCurrentTaskId(taskId);
    setVisualizationData(null);
    setCoreMetrics(null);
    setSelectedPoint(null);
    setSelectedSpriteImage(null);
    const epochs = await fetchAvailableEpochs(taskId);
    const firstEpoch = epochs.length > 0 ? epochs[0] : 1;
    setCurrentEpoch(firstEpoch);
    loadVisualizationData(taskId, firstEpoch);
    fetchCoreMetrics(taskId, firstEpoch);
  };

  // Handle epoch change
  const handleEpochChange = (epoch: number) => {
    setCurrentEpoch(epoch);
    if (currentTaskId) {
      loadVisualizationData(currentTaskId, epoch);
      fetchCoreMetrics(currentTaskId, epoch);
    }
  };

  // Handle point click
  const handlePointClick = (event: any) => {
    if (event.points && event.points.length > 0) {
      const point = event.points[0];
      const pointData = point.customdata;
      
      console.log('[Point Click] customdata:', pointData);
      console.log('[Point Click] task_type:', visualizationData?.task_type);
      
      // For detection tasks: customdata = [index, label, score, 'detection', image_id]
      // For classification tasks: customdata = [index, label, prediction, type]
      const isDetection = visualizationData?.task_type === 'detection';
      
      console.log('[Point Click] isDetection:', isDetection, 'imageId:', isDetection ? pointData[4] : undefined);
      
      if (currentTaskId) {
        const clickedData = {
          index: pointData[0],
          label: pointData[1],
          prediction: pointData[5] ?? pointData[2],
          type: pointData[3],
          imageId: isDetection ? pointData[4] : undefined,
          iou: isDetection ? pointData[6] : undefined,
          status: isDetection ? pointData[7] : undefined
        };
        setSelectedPoint(clickedData);
        setLoadingSelectedSprite(true);
        fetchPointImage(currentTaskId, pointData[0], isDetection ? pointData[4] : undefined)
          .then((imgUrl) => setSelectedSpriteImage(imgUrl))
          .finally(() => setLoadingSelectedSprite(false));
      }
    }
  };

  // Load sprite image for hovered point
  const loadHoveredSpriteImage = useCallback(async (taskId: string, pointIndex: number, imageId?: number) => {
    setLoadingHoveredSprite(true);
    try {
      // For detection tasks, use image endpoint with image_id
      if (visualizationData?.task_type === 'detection' && imageId !== undefined) {
        const response = await axios.get(`/api/v1/visualization/${taskId}/image/${imageId}`, {
          params: {
            epoch: currentEpoch,
            instance_index: pointIndex,
            draw_boxes: true
          }
        });
        setHoveredSpriteImage(response.data.image_url);
      } else {
        // For classification tasks, use sprite endpoint with point index
        const response = await axios.get(`/api/v1/visualization/${taskId}/sprite/${pointIndex}`);
        setHoveredSpriteImage(response.data.imgUrl);
      }
    } catch (error) {
      console.error('Failed to load hovered sprite image:', error);
      setHoveredSpriteImage(null);
    } finally {
      setLoadingHoveredSprite(false);
    }
  }, [visualizationData, currentEpoch]);

  // Handle point hover
  const handlePointHover = (event: any) => {
    if (event.points && event.points.length > 0) {
      const point = event.points[0];
      const pointData = point.customdata;
      
      const isDetection = visualizationData?.task_type === 'detection';
      
      const hoveredData = {
        index: pointData[0],
        label: pointData[1],
        prediction: pointData[5] ?? pointData[2],
        type: pointData[3],
        imageId: isDetection ? pointData[4] : undefined,
        iou: isDetection ? pointData[6] : undefined,
        status: isDetection ? pointData[7] : undefined
      };
      
      setHoveredPoint(hoveredData);
      
      // Get mouse position
      setHoverPosition({
        x: event.event.clientX,
        y: event.event.clientY
      });
      
      // Load sprite image for hovered point
      if (currentTaskId) {
        loadHoveredSpriteImage(currentTaskId, pointData[0], isDetection ? pointData[4] : undefined);
      }
    }
  };

  // Handle point unhover
  const handlePointUnhover = () => {
    setHoveredPoint(null);
    setHoverPosition(null);
    setHoveredSpriteImage(null);
  };

  // Detection plot data generator
  const getDetectionPlotData = (): any[] => {
    if (!visualizationData || !visualizationData.bounding_boxes) return [];

    const {
      embedding_2d,
      labels,
      detection_scores,
      image_ids,
      classes,
      matched_ious,
      matched_pred_labels,
      detection_status
    } = visualizationData;
    
    // Keep class order stable so point colors align with backend/background semantics.
    const orderedClasses = (classes && classes.length > 0) ? classes : Array.from(new Set(labels));
    const labelSet = new Set(labels);
    const uniqueClasses = orderedClasses.filter((cls: string) => labelSet.has(cls));
    
    // Create color map
    const tab10Colors = [
      [31, 119, 180], [255, 127, 14], [44, 160, 44], 
      [214, 39, 40], [148, 103, 189], [140, 86, 75],
      [227, 119, 194], [127, 127, 127], [188, 189, 34], 
      [23, 190, 207]
    ];
    
    const colorMap: { [key: string]: string } = {};
    uniqueClasses.forEach((cls: string) => {
      const clsIdx = orderedClasses.indexOf(cls);
      const color = tab10Colors[(clsIdx >= 0 ? clsIdx : 0) % tab10Colors.length];
      colorMap[cls] = `rgb(${color[0]}, ${color[1]}, ${color[2]})`;
    });

    const toClassName = (value: number | string | undefined | null): string => {
      if (value === undefined || value === null) return 'unknown';
      if (typeof value === 'number') {
        if (value < 0) return 'no match';
        return orderedClasses[value] || String(value);
      }

      const trimmed = String(value).trim();
      const numeric = Number(trimmed);
      if (trimmed !== '' && !Number.isNaN(numeric)) {
        if (numeric < 0) return 'no match';
        return orderedClasses[numeric] || trimmed;
      }

      return trimmed;
    };

    const getScore = (idx: number) => detection_scores?.[idx] ?? 0;
    const getPredName = (idx: number) => (
      matched_pred_labels && matched_pred_labels[idx] !== undefined
        ? toClassName(matched_pred_labels[idx])
        : labels[idx]
    );
    const getIou = (idx: number) => Number(matched_ious?.[idx] ?? 0);
    const hasEffectivePrediction = (idx: number) => getPredName(idx) !== 'no match' && getIou(idx) >= 0.5;
    const makeCustomData = (idx: number) => [
      idx,
      labels[idx],
      getScore(idx).toFixed(3),
      'detection',
      image_ids?.[idx],
      getPredName(idx),
      getIou(idx).toFixed(3),
      detection_status?.[idx] ?? ''
    ];
    const hovertemplate = '<b>Index:</b> %{customdata[0]}<br>' +
      '<b>GT:</b> %{customdata[1]}<br>' +
      '<b>Pred:</b> %{customdata[5]}<br>' +
      '<b>Score:</b> %{customdata[2]}<br>' +
      '<b>Image ID:</b> %{customdata[4]}<br>' +
      '<b>IoU:</b> %{customdata[6]}<br>' +
      '<b>Status:</b> %{customdata[7]}<extra></extra>';

    // Group instances by ground-truth class. Solid fill shows GT class;
    // colored outer rings below show predicted class for mismatched detections.
    const traces: any[] = [];
    uniqueClasses.forEach((cls: string) => {
      const classIndices = labels
        .map((label, idx) => ({ label, idx }))
        .filter(item => item.label === cls && getScore(item.idx) >= scoreThreshold)
        .map(item => item.idx);
      
      if (classIndices.length === 0) return;

      traces.push({
        x: classIndices.map(i => embedding_2d[i][0]),
        y: classIndices.map(i => embedding_2d[i][1]),
        mode: 'markers',
        type: 'scattergl',
        name: cls,
        marker: {
          color: classIndices.map(i => hasEffectivePrediction(i) ? colorMap[cls] : 'rgb(150, 150, 150)'),
          size: 6,
          opacity: 0.7
        },
        customdata: classIndices.map(makeCustomData),
        hovertemplate,
        showlegend: true
      });
    });

    // Wrong-class detections: outer ring uses predicted-class color.
    uniqueClasses.forEach((predCls: string) => {
      const ringIndices = labels
        .map((label, idx) => ({ label, idx }))
        .filter(item =>
          getScore(item.idx) >= scoreThreshold &&
          hasEffectivePrediction(item.idx) &&
          getPredName(item.idx) === predCls &&
          item.label !== predCls
        )
        .map(item => item.idx);

      if (ringIndices.length === 0) return;

      traces.push({
        x: ringIndices.map(i => embedding_2d[i][0]),
        y: ringIndices.map(i => embedding_2d[i][1]),
        mode: 'markers',
        type: 'scattergl',
        name: `${predCls} predicted ring`,
        marker: {
          color: 'rgba(0, 0, 0, 0)',
          size: 11,
          symbol: 'circle-open',
          line: {
            color: colorMap[predCls],
            width: 2.5
          },
          opacity: 1
        },
        customdata: ringIndices.map(makeCustomData),
        hovertemplate,
        showlegend: false
      });
    });

    return traces;
  };

  // Prepare plot data - å®Œå…¨æŒ‰ç…§åŽŸç‰ˆçš„æ–¹å¼å¤„ç†åæ ‡
  const getPlotData = (): any[] => {
    if (!visualizationData) return [];

    const taskType = visualizationData.task_type || 'classification';
    const pointOpacity = 0.8;
    const correctSize = 5;
    const incorrectOuterSize = 8;
    const incorrectInnerSize = 6;

    // Detection task visualization
    if (taskType === 'detection') {
      return getDetectionPlotData();
    }

    // Classification task visualization (existing code)
    const { embedding_2d, labels, label_colors, predictions, train_num, test_num } = visualizationData;
    
    if (!embedding_2d || !labels || !label_colors) return [];

    // Group points by class and prediction status
    const classes = visualizationData.classes || [];
    const traces: any[] = [];

    // Create color map from classes - Tab10 color scheme
    const tab10Colors = [
      [31, 119, 180],   // blue
      [255, 127, 14],   // orange
      [44, 160, 44],    // green
      [214, 39, 40],    // red
      [148, 103, 189],  // purple
      [140, 86, 75],    // brown
      [227, 119, 194],  // pink
      [127, 127, 127],  // gray
      [188, 189, 34],   // olive
      [23, 190, 207]    // cyan
    ];
    
    const colorMap: { [key: string]: string } = {};
    classes.forEach((cls: string, idx: number) => {
      const color = tab10Colors[idx % tab10Colors.length];
      colorMap[cls] = `rgb(${color[0]}, ${color[1]}, ${color[2]})`;
    });

    // Separate training and testing data
    const trainIndices = Array.from({ length: train_num || 50000 }, (_, i) => i);
    const testIndices = Array.from({ length: test_num || 10000 }, (_, i) => (train_num || 50000) + i);

    // For each class, create traces for correct and incorrect predictions
    classes.forEach((cls: string, clsIdx: number) => {
      // Training data - correct predictions
      if (showTraining && predictions) {
        const correctTrainPoints = trainIndices.filter(i => 
          i < labels.length && 
          i < predictions.length && 
          i < embedding_2d.length &&
          labels[i] === cls && 
          predictions[i] === cls
        );
        
        if (correctTrainPoints.length > 0) {
          traces.push({
            x: correctTrainPoints.map(i => embedding_2d[i][0]),
            y: correctTrainPoints.map(i => embedding_2d[i][1]),
            mode: 'markers',
            type: 'scattergl', // Use WebGL for better performance
            name: `${cls} (train)`,
            marker: {
              color: colorMap[cls],
              size: correctSize,
              opacity: pointOpacity
            },
            customdata: correctTrainPoints.map(i => [i, labels[i], predictions[i], 'train']),
            hovertemplate: '<b>Index:</b> %{customdata[0]}<br>' +
                          '<b>Label:</b> %{customdata[1]}<br>' +
                          '<b>Prediction:</b> %{customdata[2]}<br>' +
                          '<b>Type:</b> %{customdata[3]}<extra></extra>',
            showlegend: clsIdx === 0
          });
        }

        // Training data - incorrect predictions (outer circle)
        const incorrectTrainPoints = trainIndices.filter(i => 
          i < labels.length && 
          i < predictions.length && 
          i < embedding_2d.length &&
          labels[i] === cls && 
          predictions[i] !== cls
        );
        
        if (incorrectTrainPoints.length > 0) {
          traces.push({
            x: incorrectTrainPoints.map(i => embedding_2d[i][0]),
            y: incorrectTrainPoints.map(i => embedding_2d[i][1]),
            mode: 'markers',
            type: 'scattergl', // Use WebGL for better performance
            name: `${cls} (wrong)`,
            marker: {
              color: colorMap[cls],
              size: incorrectOuterSize,
              symbol: 'circle-open',
              line: { width: 2.5 },
              opacity: pointOpacity
            },
            customdata: incorrectTrainPoints.map(i => [i, labels[i], predictions[i], 'train']),
            hovertemplate: '<b>Index:</b> %{customdata[0]}<br>' +
                          '<b>Label:</b> %{customdata[1]}<br>' +
                          '<b>Prediction:</b> %{customdata[2]}<br>' +
                          '<b>Type:</b> %{customdata[3]}<extra></extra>',
            showlegend: false
          });
        }
      }

      // Testing data
      if (showTesting) {
        const testPoints = testIndices.filter(i => 
          i < labels.length && 
          i < embedding_2d.length &&
          labels[i] === cls
        );
        
        if (testPoints.length > 0) {
          traces.push({
            x: testPoints.map(i => embedding_2d[i][0]),
            y: testPoints.map(i => embedding_2d[i][1]),
            mode: 'markers',
            type: 'scattergl', // Use WebGL for better performance
            name: `${cls} (test)`,
            marker: {
              color: colorMap[cls],
              size: correctSize,
              opacity: 0.6,
              symbol: 'diamond'
            },
            customdata: testPoints.map(i => [i, labels[i], (predictions && predictions[i]) || labels[i], 'test']),
            hovertemplate: '<b>Index:</b> %{customdata[0]}<br>' +
                          '<b>Label:</b> %{customdata[1]}<br>' +
                          '<b>Prediction:</b> %{customdata[2]}<br>' +
                          '<b>Type:</b> %{customdata[3]}<extra></extra>',
            showlegend: false
          });
        }
      }
    });

    // Incorrect predictions inner points (predicted class color)
    if (showTraining && predictions) {
      classes.forEach((cls: string) => {
        const incorrectPredPoints = trainIndices.filter(i =>
          i < labels.length &&
          i < predictions.length &&
          i < embedding_2d.length &&
          predictions[i] === cls &&
          labels[i] !== predictions[i]
        );

        if (incorrectPredPoints.length > 0) {
          traces.push({
            x: incorrectPredPoints.map(i => embedding_2d[i][0]),
            y: incorrectPredPoints.map(i => embedding_2d[i][1]),
            mode: 'markers',
            type: 'scattergl',
            name: `${cls} (pred)`,
            marker: {
              color: colorMap[cls],
              size: incorrectInnerSize,
              opacity: pointOpacity
            },
            customdata: incorrectPredPoints.map(i => [i, labels[i], predictions[i], 'train']),
            hovertemplate: '<b>Index:</b> %{customdata[0]}<br>' +
                          '<b>Label:</b> %{customdata[1]}<br>' +
                          '<b>Prediction:</b> %{customdata[2]}<br>' +
                          '<b>Type:</b> %{customdata[3]}<extra></extra>',
            showlegend: false
          });
        }
      });
    }

    return traces;
  };

  // Prepare layout with background image - å®Œå…¨æŒ‰ç…§åŽŸç‰ˆçš„åæ ‡ç³»ç»Ÿ
  const getPlotLayout = (): any => {
    const layout: any = {
      autosize: true,
      margin: { l: 0, r: 0, t: 0, b: 0 },
      xaxis: {
        showgrid: true,
        gridcolor: 'rgba(0, 0, 0, 0.15)',
        zeroline: false,
        showticklabels: false,
        showline: false,
        constrain: 'domain'
      },
      yaxis: {
        showgrid: true,
        gridcolor: 'rgba(0, 0, 0, 0.15)',
        zeroline: false,
        showticklabels: false,
        showline: false,
        scaleanchor: 'x',
        scaleratio: 1,
        constrain: 'domain'
      },
      hovermode: 'closest',
      showlegend: false,
      plot_bgcolor: '#ffffff',
      paper_bgcolor: '#ffffff',
      dragmode: 'pan',
      // Keep user zoom/pan stable during hover-triggered React re-renders.
      uirevision: `${currentTaskId || 'none'}-${currentEpoch}`
    };

    // Add background image - ä½¿ç”¨åŽŸç‰ˆçš„åæ ‡æ˜ å°„
    // æ³¨æ„ï¼šmatplotlib çš„ imshow ä½¿ç”¨ (x_min, x_max, y_max, y_min) çš„é¡ºåº
    // è¿™æ„å‘³ç€ Y è½´æ˜¯ä»Žä¸Šåˆ°ä¸‹çš„ï¼Œéœ€è¦åœ¨ Plotly ä¸­æ­£ç¡®æ˜ å°„
    if (showBackground && visualizationData?.background_image) {
      const grid = visualizationData.grid || [];
      const hasGrid = Array.isArray(grid) && grid.length >= 4;
      // grid = [x_min, y_min, x_max, y_max]
      let xMin = hasGrid ? grid[0] : 0;
      let yMin = hasGrid ? grid[1] : 0;
      let xMax = hasGrid ? grid[2] : 1;
      let yMax = hasGrid ? grid[3] : 1;

      // Compatibility with autodl_mnist_fmnist_package:
      // background is often generated on (embedding range + 10% pad), while
      // some scale.npy/grid values are raw. Keep an explicit range mode.
      const emb = visualizationData.embedding_2d || [];
      const canUseEmbedding = emb.length > 0;
      const useEmbeddingRange = canUseEmbedding;
      if (useEmbeddingRange && canUseEmbedding) {
        const xs = emb.map((p: number[]) => p[0]);
        const ys = emb.map((p: number[]) => p[1]);
        const embXMin = Math.min(...xs);
        const embXMax = Math.max(...xs);
        const embYMin = Math.min(...ys);
        const embYMax = Math.max(...ys);
        const embXSpan = Math.max(embXMax - embXMin, 1e-8);
        const embYSpan = Math.max(embYMax - embYMin, 1e-8);

        const xPad = embXSpan * 0.1;
        const yPad = embYSpan * 0.1;
        xMin = embXMin - xPad;
        xMax = embXMax + xPad;
        yMin = embYMin - yPad;
        yMax = embYMax + yPad;
      }

      const xMinPad = xMin;
      const xMaxPad = xMax;
      const yMinPad = yMin;
      const yMaxPad = yMax;

      const imgX = xMin;
      const imgY = yMax;
      const imgSizeY = yMax - yMin;
      const xAnchor: 'left' = 'left';
      const yAnchor: 'top' = 'top';

      layout.images = [{
        source: renderedBackgroundImage || visualizationData.background_image,
        xref: 'x',
        yref: 'y',
        x: imgX,
        y: imgY,
        sizex: xMax - xMin,
        sizey: imgSizeY,
        sizing: 'stretch',
        opacity: 0.3,
        layer: 'below',
        xanchor: xAnchor,
        yanchor: yAnchor
      }];
      
      // è®¾ç½®æ­£æ–¹å½¢åæ ‡èŒƒå›´ï¼Œé¿å…èƒŒæ™¯å›¾è¢«æ‹‰æˆæ¡å½¢
      layout.xaxis.range = [xMinPad, xMaxPad];
      layout.yaxis.range = [yMinPad, yMaxPad];
    }

    return layout;
  };

  const completedTasks = tasks.filter((task: any) => task.status === 'completed');

  return (
    <div style={{ 
      display: 'flex', 
      flexDirection: 'column',
      height: 'calc(100vh - 64px)', // Adjust for header
      overflow: 'hidden'
    }}>
      {/* Top Menu Bar - ç®€åŒ–ç‰ˆ */}
      <div style={{ 
        height: '60px', 
        borderBottom: '1px solid #eee',
        padding: '0 24px',
        display: 'flex',
        alignItems: 'center',
        background: '#fafafa',
        position: 'relative'
      }}>
        {/* Left side - Selection tools (ç§»é™¤ Bounding box selection) */}
        <Space>
          {(currentTaskId && availableEpochs.length > 0) && (
            <>
              <Button
                icon={<StepBackwardOutlined />}
                onClick={() => {
                  const idx = availableEpochs.indexOf(currentEpoch);
                  if (idx > 0) handleEpochChange(availableEpochs[idx - 1]);
                }}
                disabled={availableEpochs.indexOf(currentEpoch) <= 0}
              />
              <Slider
                style={{ width: 200 }}
                min={availableEpochs[0]}
                max={availableEpochs[availableEpochs.length - 1]}
                marks={Object.fromEntries(availableEpochs.map(e => [e, '']))}
                step={null}
                value={currentEpoch}
                onChange={handleEpochChange}
                tooltip={{ formatter: (value) => `Epoch ${value}` }}
              />
              <Button
                icon={<StepForwardOutlined />}
                onClick={() => {
                  const idx = availableEpochs.indexOf(currentEpoch);
                  if (idx < availableEpochs.length - 1) handleEpochChange(availableEpochs[idx + 1]);
                }}
                disabled={availableEpochs.indexOf(currentEpoch) >= availableEpochs.length - 1}
              />
              <Text>Epoch {currentEpoch} (available: {availableEpochs.length}, max: {availableEpochs[availableEpochs.length - 1]})</Text>
            </>
          )}
        </Space>

        {/* Right side - Data type checkboxes */}
        {visualizationData && visualizationData.task_type !== 'detection' && (
          <div style={{ 
            position: 'absolute',
            right: '180px',
            display: 'flex',
            alignItems: 'center',
            borderLeft: '2px solid rgba(0,0,0,0.5)', 
            paddingLeft: '10px'
          }}>
            <Checkbox checked={showTraining} onChange={(e) => setShowTraining(e.target.checked)}>
              training
            </Checkbox>
            <Checkbox checked={showTesting} onChange={(e) => setShowTesting(e.target.checked)}>
              testing
            </Checkbox>
          </div>
        )}

        {/* Reset zoom button - åŽŸç‰ˆä½ç½® */}
        <div style={{ position: 'absolute', right: '12px', top: '40px', zIndex: 1 }}>
          <Tooltip title="Reset zoom to fit all points" placement="left">
            <Button 
              icon={<HomeOutlined />} 
              style={{
                border: '1px solid rgba(0, 0, 0, 0.02)',
                background: 'white',
                boxShadow: '0 1px 3px rgba(0, 0, 0, 0.3)'
              }}
              onClick={() => {
                // Reset zoom logic
              }}
            />
          </Tooltip>
        </div>
      </div>

      {/* Main Content Area - å·¦ä¾§è¾¹æ  + å¯è§†åŒ– + å³ä¾§é¢æ¿ */}
      <div style={{ 
        display: 'flex', 
        flex: 1,
        overflow: 'hidden',
        position: 'relative'
      }}>
        {/* Left Sidebar - DeepDebugger */}
        <div style={{
          minWidth: '280px',
          width: '280px',
          borderRight: '1px solid rgba(0, 0, 0, 0.1)',
          background: '#fafafa',
          display: 'flex',
          flexDirection: 'column',
          overflowY: 'auto'
        }}>
          {/* Data Selection */}
          <div style={{ 
            padding: '16px',
            borderBottom: '1px solid rgba(0, 0, 0, 0.1)'
          }}>
            <Title level={5} style={{ margin: '0 0 12px 0' }}>DATA</Title>
            <Select
              style={{ width: '100%', marginBottom: '12px' }}
              placeholder="Select a task or dataset"
              value={currentTaskId}
              onChange={handleTaskSelect}
              loading={loading}
              size="small"
            >
              {/* Completed training tasks */}
              {completedTasks.length > 0 && (
                <Select.OptGroup label="Training Tasks">
                  {completedTasks.map((task: any) => (
                    <Option key={task.task_id} value={task.task_id}>
                      <Space size="small">
                        <span>{task.task_id.slice(0, 8)}...</span>
                        <TaskTypeIndicator 
                          taskType={task.task_type || 'classification'} 
                          size="small"
                        />
                      </Space>
                    </Option>
                  ))}
                </Select.OptGroup>
              )}
              
              {/* Available datasets */}
              {datasets.filter(d => isVisualizableDataset(d)).length > 0 && (
                <Select.OptGroup label="Datasets">
                  {datasets
                    .filter(d => isVisualizableDataset(d))
                    .map((dataset: any) => (
                      <Option key={dataset.name} value={dataset.name}>
                        <Space size="small">
                          <span>{dataset.name}</span>
                          <TaskTypeIndicator 
                            taskType={dataset.task_type || 'classification'} 
                            size="small"
                          />
                        </Space>
                      </Option>
                    ))}
                </Select.OptGroup>
              )}
            </Select>
            
            {visualizationData && (
              <div style={{ fontSize: '12px' }}>
                <div style={{ marginBottom: '8px' }}>
                  <TaskTypeIndicator 
                    taskType={visualizationData.task_type || 'classification'} 
                    size="small"
                  />
                </div>
                <div style={{ marginBottom: '4px' }}>
                  <Text type="secondary">
                    {visualizationData.task_type === 'detection' ? 'Instances: ' : 'Points: '}
                  </Text>
                  <Text strong>
                    {visualizationData.task_type === 'detection' 
                      ? visualizationData.num_instances || 0
                      : visualizationData.embedding_2d?.length || 0}
                  </Text>
                </div>
              </div>
            )}
          </div>

          {/* DeepDebugger Function Panel */}
          {currentTaskId && (
            <div style={{ 
              padding: '16px',
              borderBottom: '1px solid rgba(0, 0, 0, 0.1)',
              flex: 1
            }}>
              <Title level={5} style={{ margin: '0 0 12px 0' }}>DEEPDEBUGGER</Title>
              <FunctionPanel
                taskId={currentTaskId}
                currentEpoch={currentEpoch}
              />
            </div>
          )}

          {/* Core Metrics Panel */}
          {coreMetrics && (
            <div style={{ padding: '16px', borderBottom: '1px solid rgba(0,0,0,0.1)' }}>
              <Title level={5} style={{ margin: '0 0 12px 0' }}>评估指标（Epoch {coreMetrics.epoch ?? currentEpoch}）</Title>
              <Row gutter={[8, 8]}>
                {visualizationData?.task_type !== 'detection' && (
                  <>
                    <Col span={24}>
                      <Card size="small" bodyStyle={{ padding: '8px 12px' }}>
                        <Statistic
                          title={<span style={{ fontSize: 11 }}>Accuracy</span>}
                          value={typeof coreMetrics.accuracy === 'number' ? (coreMetrics.accuracy * 100).toFixed(2) : '--'}
                          suffix={typeof coreMetrics.accuracy === 'number' ? '%' : ''}
                          valueStyle={{ fontSize: 14 }}
                        />
                      </Card>
                    </Col>
                    <Col span={24}>
                      <Card size="small" bodyStyle={{ padding: '8px 12px' }}>
                        <Statistic
                          title={<span style={{ fontSize: 11 }}>Loss</span>}
                          value={typeof coreMetrics.loss === 'number' ? coreMetrics.loss.toFixed(4) : '--'}
                          valueStyle={{ fontSize: 14 }}
                        />
                      </Card>
                    </Col>
                  </>
                )}
                <Col span={24}>
                  <Card size="small" bodyStyle={{ padding: '8px 12px' }}>
                    <Statistic
                      title={<span style={{ fontSize: 11 }}>Precision</span>}
                      value={typeof coreMetrics.precision === 'number' ? (coreMetrics.precision * 100).toFixed(2) : '--'}
                      suffix={typeof coreMetrics.precision === 'number' ? '%' : ''}
                      valueStyle={{ fontSize: 14 }}
                    />
                  </Card>
                </Col>
                <Col span={24}>
                  <Card size="small" bodyStyle={{ padding: '8px 12px' }}>
                    <Statistic
                      title={<span style={{ fontSize: 11 }}>Recall</span>}
                      value={typeof coreMetrics.recall === 'number' ? (coreMetrics.recall * 100).toFixed(2) : '--'}
                      suffix={typeof coreMetrics.recall === 'number' ? '%' : ''}
                      valueStyle={{ fontSize: 14 }}
                    />
                  </Card>
                </Col>
                {visualizationData?.task_type !== 'detection' && (
                  <Col span={24}>
                    <Card size="small" bodyStyle={{ padding: '8px 12px' }}>
                      <Statistic
                        title={<span style={{ fontSize: 11 }}>F1</span>}
                        value={typeof coreMetrics.f1 === 'number' ? (coreMetrics.f1 * 100).toFixed(2) : '--'}
                        suffix={typeof coreMetrics.f1 === 'number' ? '%' : ''}
                        valueStyle={{ fontSize: 14 }}
                      />
                    </Card>
                  </Col>
                )}
                {visualizationData?.task_type === 'detection' && (
                  <Col span={24}>
                    <Card size="small" bodyStyle={{ padding: '8px 12px' }}>
                      <Statistic
                        title={<span style={{ fontSize: 11 }}>mAP50 / mAP50-95</span>}
                        value={
                          typeof coreMetrics.map50 === 'number'
                            ? `${(coreMetrics.map50 * 100).toFixed(2)}% / ${
                                typeof coreMetrics.map50_95 === 'number'
                                  ? `${(coreMetrics.map50_95 * 100).toFixed(2)}%`
                                  : '--'
                              }`
                            : '--'
                        }
                        valueStyle={{ fontSize: 14 }}
                      />
                    </Card>
                  </Col>
                )}
                {visualizationData?.task_type === 'detection' && (
                  <Col span={24}>
                    <Card size="small" bodyStyle={{ padding: '8px 12px' }}>
                      <Statistic
                        title={<span style={{ fontSize: 11 }}>Mean IoU</span>}
                        value={typeof coreMetrics.mean_iou === 'number' ? coreMetrics.mean_iou.toFixed(4) : '--'}
                        valueStyle={{ fontSize: 14 }}
                      />
                    </Card>
                  </Col>
                )}
                {visualizationData?.task_type !== 'detection' && (
                  <Col span={24}>
                    <div style={{ fontSize: 11, color: '#666', padding: '2px 4px' }}>
                      Train Acc: {typeof coreMetrics.train_accuracy === 'number' ? `${(coreMetrics.train_accuracy * 100).toFixed(2)}%` : '--'}
                      {' | '}
                      Test Acc: {typeof coreMetrics.test_accuracy === 'number' ? `${(coreMetrics.test_accuracy * 100).toFixed(2)}%` : '--'}
                    </div>
                  </Col>
                )}
                {visualizationData?.task_type === 'detection' && (
                  <Col span={24}>
                    <div style={{ fontSize: 11, color: '#666', padding: '2px 4px' }}>
                      {'Precision/Recall use matched detections at IoU >= 0.5.'}
                    </div>
                  </Col>
                )}
              </Row>
            </div>
          )}
        </div>

        {/* Center - Visualization */}
        <div style={{ 
          position: 'relative',
          flexGrow: 1,
          background: '#fff'
        }}>
          {visualizationData && (
            <div style={{
              position: 'absolute',
              top: 8,
              left: 8,
              zIndex: 2,
              background: 'rgba(255,255,255,0.9)',
              border: '1px solid #ddd',
              borderRadius: 4,
              fontSize: 12,
              padding: '2px 6px'
            }}>
              Background: {visualizationData.background_source || 'unknown'} | flipY: {flipBackgroundY ? 'ON' : 'OFF'}
            </div>
          )}
          {/* Visualization Canvas */}
          {loading ? (
            <div style={{ 
              display: 'flex', 
              justifyContent: 'center', 
              alignItems: 'center', 
              height: '100%' 
            }}>
              <Spin size="large" />
            </div>
          ) : visualizationData ? (
            <Plot
              key={`viz-${currentTaskId || 'none'}-${currentEpoch}-${flipBackgroundY}`}
              data={getPlotData()}
              layout={getPlotLayout()}
              style={{ width: '100%', height: '100%' }}
              config={{ 
                displayModeBar: true,
                displaylogo: false,
                modeBarButtonsToRemove: ['lasso2d', 'select2d'],
                scrollZoom: true
              }}
              onClick={handlePointClick}
              onHover={handlePointHover}
              onUnhover={handlePointUnhover}
              useResizeHandler={true}
            />
          ) : (
            <div style={{ 
              display: 'flex', 
              justifyContent: 'center', 
              alignItems: 'center', 
              height: '100%',
              color: '#999'
            }}>
              Select a task to view visualization
            </div>
          )}

          {/* Hover Tooltip - åªæ˜¾ç¤ºå›¾ç‰‡ */}
          {hoveredPoint && hoverPosition && (
            <div
              style={{
                position: 'fixed',
                left: hoverPosition.x + 15,
                top: hoverPosition.y + 15,
                zIndex: 1000,
                background: 'white',
                borderRadius: 4,
                boxShadow: '0 4px 12px rgba(0, 0, 0, 0.15)',
                padding: 8,
                maxWidth: 200,
                pointerEvents: 'none'
              }}
            >
              {loadingHoveredSprite ? (
                <div style={{ textAlign: 'center', padding: 20 }}>
                  <Spin size="small" />
                </div>
              ) : hoveredSpriteImage ? (
                <div>
                  <Image
                    src={hoveredSpriteImage}
                    alt={`Sample ${hoveredPoint.index}`}
                    width={180}
                    preview={false}
                    style={{ 
                      border: '1px solid #e8e8e8',
                      borderRadius: 4
                    }}
                  />
                  {/* åˆ†ç±»ä»»åŠ¡ï¼šæ˜¾ç¤ºé¢„æµ‹ç±»åˆ«ä¸ŽçœŸå®žç±»åˆ« */}
                  {visualizationData?.task_type !== 'detection' && (
                    <div style={{ fontSize: 11, marginTop: 4, textAlign: 'center' }}>
                      <div><strong>True:</strong> {hoveredPoint.label}</div>
                      <div><strong>Pred:</strong> {hoveredPoint.prediction}</div>
                    </div>
                  )}
                  {/* æ£€æµ‹ä»»åŠ¡ï¼šæ˜¾ç¤º IoU ä¿¡æ¯ï¼ˆå¦‚æžœæœ‰ï¼‰ */}
                  {visualizationData?.task_type === 'detection' && (
                    <div style={{ fontSize: 11, marginTop: 4, textAlign: 'center' }}>
                      <div><strong>GT:</strong> {hoveredPoint.label}</div>
                      <div><strong>Pred:</strong> {hoveredPoint.prediction}</div>
                      {hoveredPoint.iou !== undefined && <div><strong>IoU:</strong> {hoveredPoint.iou}</div>}
                    </div>
                  )}
                </div>
              ) : (
                <div style={{ fontSize: 11, color: '#999', padding: 10 }}>
                  No image available
                </div>
              )}
            </div>
          )}
        </div>

        {/* Right Panel - Recommended Samples - 360px å›ºå®šå®½åº¦ */}
        <div style={{ 
          minWidth: '300px',
          width: '360px',
          borderLeft: '1px solid rgba(0, 0, 0, 0.1)',
          background: '#fafafa',
          display: 'flex',
          flexDirection: 'column',
          height: '100%',
          overflowY: 'auto'
          }}>
          {selectedPoint && (
            <Card
              size="small"
              title="Selected Sample"
              style={{ margin: '16px 16px 12px 16px' }}
            >
              {loadingSelectedSprite ? (
                <div style={{ textAlign: 'center', padding: 16 }}>
                  <Spin size="small" />
                </div>
              ) : selectedSpriteImage ? (
                <Image
                  src={selectedSpriteImage}
                  alt={`Sample ${selectedPoint.index}`}
                  width="100%"
                  preview={false}
                  style={{ border: '1px solid #e8e8e8', borderRadius: 4 }}
                />
              ) : (
                <div style={{ fontSize: 12, color: '#999' }}>No image available</div>
              )}
              <div style={{ fontSize: 11, marginTop: 8 }}>
                <div><strong>Index:</strong> {selectedPoint.index}</div>
                <div><strong>Label:</strong> {selectedPoint.label}</div>
                {selectedPoint.prediction !== undefined && (
                  <div><strong>Pred:</strong> {selectedPoint.prediction}</div>
                )}
                {selectedPoint.imageId !== undefined && (
                  <div><strong>Image ID:</strong> {selectedPoint.imageId}</div>
                )}
                {visualizationData?.task_type === 'detection' && selectedPoint.iou !== undefined && (
                  <div><strong>IoU:</strong> {selectedPoint.iou}</div>
                )}
                {visualizationData?.task_type === 'detection' && selectedPoint.status !== undefined && (
                  <div><strong>Status:</strong> {selectedPoint.status}</div>
                )}
              </div>
            </Card>
          )}
          {currentTaskId ? (
            <QueryResultsPanel 
              taskId={currentTaskId} 
              currentEpoch={currentEpoch} 
            />
          ) : (
            <div style={{ 
              padding: '40px 20px',
              textAlign: 'center',
              color: '#999'
            }}>
              <Text type="secondary">
                Select a task to see recommendations
              </Text>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default VisualizationPageNew;

