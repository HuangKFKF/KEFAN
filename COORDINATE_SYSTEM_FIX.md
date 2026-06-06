# 坐标系统修复总结

## 问题分析

用户反馈布局比例不对，背景和样本点的坐标系统有问题。

## 原版坐标系统分析

### 1. 坐标范围计算（`get_epoch_plot_measures`）

```python
# 从 embedding 计算范围
ebd_min = np.min(embedded, axis=0)
ebd_max = np.max(embedded, axis=0)
ebd_extent = ebd_max - ebd_min

# 扩展 10%
x_min, y_min = ebd_min - 0.1 * ebd_extent
x_max, y_max = ebd_max + 0.1 * ebd_extent

# 强制为正方形
x_min = min(x_min, y_min)
y_min = min(x_min, y_min)
x_max = max(x_max, y_max)
y_max = max(x_max, y_max)
```

**关键点**：
- 坐标范围是**正方形**的（x 和 y 范围相同）
- 扩展 10% 的边距
- 返回 `[x_min, y_min, x_max, y_max]`

### 2. 背景图片生成（`get_background`）

```python
# 使用 matplotlib 的 imshow
cls_plot.set_extent((x_min, x_max, y_max, y_min))  # 注意 y_max, y_min 的顺序
ax.set_xlim((x_min, x_max))
ax.set_ylim((y_min, y_max))
```

**关键点**：
- matplotlib 的 `imshow` 使用 `(x_min, x_max, y_max, y_min)` 的顺序
- Y 轴是**从上到下**的
- 背景图片是正方形的（154x154 像素）

### 3. 样本点坐标

- 直接使用 `embedding_2d` 的原始坐标
- **没有任何缩放或变换**
- 坐标在 grid 范围内

## 验证结果

```
Grid (background bounds): [-23.3259, -23.3259, 38.1033, 38.1033]
  - X range: [-23.3259, 38.1033]
  - Y range: [-23.3259, 38.1033]
  - Size: 61.4292 x 61.4292 (正方形)

Embedding:
  - X range: [-16.9794, 33.0958]
  - Y range: [-19.1273, 22.8591]
  - Grid usage: X=81.5%, Y=68.3%

Background image:
  - Size: 154 x 154 (正方形)
  - Aspect ratio: 1.0
```

## 修复方案

### 1. Plotly 布局配置

```typescript
layout: {
  xaxis: {
    constrain: 'domain'  // 约束到 domain
  },
  yaxis: {
    scaleanchor: 'x',    // 锁定到 x 轴
    scaleratio: 1,       // 1:1 比例
    constrain: 'domain'  // 约束到 domain
  },
  dragmode: 'pan'        // 平移模式
}
```

### 2. 背景图片映射

```typescript
// matplotlib 的 imshow 使用 (x_min, x_max, y_max, y_min)
// Plotly 需要正确映射 Y 轴方向
images: [{
  x: grid[0],           // x_min
  y: grid[3],           // y_max (从顶部开始)
  sizex: grid[2] - grid[0],
  sizey: grid[3] - grid[1],
  xanchor: 'left',
  yanchor: 'top'        // 从顶部锚定
}]
```

### 3. 坐标范围

```typescript
xaxis.range = [grid[0], grid[2]]  // [x_min, x_max]
yaxis.range = [grid[1], grid[3]]  // [y_min, y_max]
```

## 关键修复点

1. **Y 轴方向**：matplotlib 的 imshow 从上到下，Plotly 需要使用 `yanchor: 'top'`
2. **纵横比**：使用 `scaleanchor` 和 `scaleratio` 保持 1:1
3. **约束**：使用 `constrain: 'domain'` 防止坐标轴变形
4. **正方形网格**：grid 本身就是正方形的，不需要额外处理

## 测试验证

运行以下脚本验证：
```bash
python test_viz_coordinates.py
python test_background_image.py
```

## 下一步

1. 刷新浏览器查看效果
2. 验证背景图片和样本点是否对齐
3. 检查缩放和平移是否正常工作
