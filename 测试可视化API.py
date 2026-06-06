import requests

task_id = '0c638a7e-ca72-480d-8963-a964422ce266'

print("测试可视化API...")
print(f"任务ID: {task_id}\n")

for epoch in [1, 2, 3]:
    r = requests.get(f'http://localhost:8001/api/v1/visualization/{task_id}/epoch/{epoch}')
    print(f"Epoch {epoch}:")
    print(f"  状态码: {r.status_code}")
    
    if r.status_code == 200:
        data = r.json()
        print(f"  数据点数: {len(data.get('embeddings', []))}")
        print(f"  训练准确率: {data.get('train_acc', 0):.4f}")
        print(f"  测试准确率: {data.get('test_acc', 0):.4f}")
    else:
        print(f"  错误: {r.text}")
    print()
