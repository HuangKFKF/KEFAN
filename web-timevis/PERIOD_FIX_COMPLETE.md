# Period Parameter Fix

## Problem
Recommender was failing with "Found array with 0 feature(s)" error when trying to create recommendations for tasks with limited epochs.

## Root Cause
The `Recommender` class uses a `period` parameter (default 80) to calculate velocity and acceleration from trajectory data. When a task only has 1 epoch:
- Trajectory shape: `(50000, 1, 2)`
- Period requested: 80
- Result: Trying to access last 80 time steps from only 1 available → empty arrays for velocity and acceleration

## Solution
Modified `get_or_create_recommender()` in `recommendation_service.py` to dynamically calculate period based on available epochs:

```python
# Calculate period dynamically based on available epochs
available_epochs = embeddings_2d.shape[1]
if period is None:
    # Use min(80, available_epochs) but at least 1
    period = min(80, max(1, available_epochs))
else:
    # Ensure period doesn't exceed available epochs
    period = min(period, available_epochs)
```

## Changes Made
- **File**: `web-timevis/backend/app/services/recommendation_service.py`
- **Function**: `get_or_create_recommender()`
- **Change**: 
  - Changed `period` parameter default from `80` to `None`
  - Added dynamic period calculation based on available epochs
  - Added logging for period value used

## How It Works
1. Load trajectory embeddings (shape: `(n_samples, n_epochs, 2)`)
2. Get number of available epochs from shape: `available_epochs = embeddings_2d.shape[1]`
3. Calculate period:
   - If `period=None`: use `min(80, available_epochs)` (at least 1)
   - If `period` specified: use `min(period, available_epochs)`
4. Pass calculated period to Recommender

## Examples
- **1 epoch available**: period = 1
- **3 epochs available**: period = 3
- **100 epochs available**: period = 80 (capped at default max)

## Status
✓ Fix applied
✓ Backend reloaded
✓ Dynamic period calculation active

## All Fixes Applied
1. ✓ **Path conversion**: WSL to Windows path conversion
2. ✓ **Proxy configuration**: setupProxy.js for API routing
3. ✓ **Period calculation**: Dynamic period based on available epochs

## Testing
1. Refresh browser page (Ctrl+F5)
2. Select a training task
3. Click "Get Recommendations" in Active Learning tab
4. Should now return 200 OK with recommended samples
5. Test Anomaly Detection
6. Verify Query Results Panel displays data

## Expected Behavior
- **Epoch 1**: period=1, recommendations based on position only
- **Epoch 2-3**: period=2-3, recommendations include velocity
- **Epoch 80+**: period=80, full trajectory analysis with velocity and acceleration
