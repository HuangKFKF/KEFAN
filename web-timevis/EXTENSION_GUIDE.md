# DeepDebugger 扩展指南

**版本**: v1.0.0  
**日期**: 2026-02-07  
**适用人群**: 开发者、研究者、贡献者

---

## 📋 目录

1. [添加新的推荐策略](#添加新的推荐策略)
2. [扩展数据模型](#扩展数据模型)
3. [添加新的API端点](#添加新的api端点)
4. [自定义可视化样式](#自定义可视化样式)
5. [集成新的算法](#集成新的算法)

---

## 添加新的推荐策略

### 场景

您想要添加一个新的推荐策略，例如 "diversity" 策略，推荐多样性最高的样本。

### 步骤

#### 1. 在原版 Vis 模块中实现算法

**文件**：`Vis/singleVis/active_sampling.py`

```python
class Recommender:
    # ... 现有代码 ...
    
    def diversity_sampling(self, budget, already_selected):
        """
        多样性采样策略
        
        Args:
            budget: 推荐数量
            already_selected: 已选择的样本索引
            
        Returns:
            selected_indices: 推荐的样本索引
            scores: 推荐分数
        """
        # 1. 计算样本之间的距离矩阵
        from sklearn.metrics.pairwise import euclidean_distances
        
        embeddings = self.data_provider.train_representation(self.iteration)
        distances = euclidean_distances(embeddings)
        
        # 2. 贪心选择：每次选择与已选样本距离最大的样本
        selected = list(already_selected)
        scores = []
        
        for _ in range(budget):
            if len(selected) == 0:
                # 第一个样本：选择最接近中心的样本
                center = embeddings.mean(axis=0)
                dists_to_center = np.linalg.norm(embeddings - center, axis=1)
                idx = np.argmin(dists_to_center)
            else:
                # 后续样本：选择与已选样本距离最大的样本
                min_dists = distances[:, selected].min(axis=1)
                min_dists[selected] = -np.inf  # 排除已选样本
                idx = np.argmax(min_dists)
            
            selected.append(idx)
            scores.append(min_dists[idx])
        
        return np.array(selected[len(already_selected):]), np.array(scores)
```

#### 2. 在 RecommendationService 中添加策略

**文件**：`backend/app/services/recommendation_service.py`

```python
class RecommendationService:
    # ... 现有代码 ...
    
    async def suggest_samples(
        self,
        task_id: int,
        epoch: int,
        strategy: str,  # 新增 "diversity" 选项
        budget: int,
        accepted_indices: List[int] = None,
        rejected_indices: List[int] = None
    ) -> Dict[str, Any]:
        # ... 现有代码 ...
        
        # 添加新策略
        if strategy == "diversity":
            selected_indices, scores = recommender.diversity_sampling(
                budget=budget,
                already_selected=already_selected
            )
        elif strategy == "interest_potential":
            # ... 现有代码 ...
        # ... 其他策略 ...
        
        # ... 现有代码 ...
```

#### 3. 更新 API 端点文档

**文件**：`backend/app/api/v1/endpoints/recommendation.py`

```python
@router.post("/suggest", response_model=SuggestResponse)
async def suggest_samples(
    request: SuggestRequest,
    db: Session = Depends(get_db)
):
    """
    推荐样本
    
    ## 推荐策略
    
    - **interest_potential**: 兴趣潜力策略（综合不确定性和代表性）
    - **random**: 随机采样策略
    - **uncertainty**: 不确定性策略（选择最不确定的样本）
    - **diversity**: 多样性策略（选择多样性最高的样本）  # 新增
    
    ## 使用示例
    
    ### 多样性策略
    ```python
    response = requests.post(
        "http://localhost:8001/api/v1/recommendation/suggest",
        json={
            "task_id": 1,
            "epoch": 3,
            "strategy": "diversity",  # 新策略
            "budget": 10
        }
    )
    ```
    """
    # ... 现有代码 ...
```

#### 4. 更新前端策略选项

**文件**：`frontend/src/components/FunctionPanel/ActiveLearningTab.tsx`

```typescript
const strategies = [
  { value: 'interest_potential', label: 'Interest Potential' },
  { value: 'random', label: 'Random' },
  { value: 'uncertainty', label: 'Uncertainty' },
  { value: 'diversity', label: