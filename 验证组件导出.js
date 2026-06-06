// 这个文件用于验证所有组件是否正确导出
// 在 web-timevis/frontend 目录下运行: node ../../验证组件导出.js

const fs = require('fs');
const path = require('path');

console.log('========================================');
console.log('验证前端组件文件');
console.log('========================================\n');

const files = [
  'src/pages/RecommendationPage.tsx',
  'src/pages/RecommendationPage.css',
  'src/components/FunctionPanel/FunctionPanel.tsx',
  'src/components/FunctionPanel/FunctionPanel.css',
  'src/components/FunctionPanel/ActiveLearningTab.tsx',
  'src/components/FunctionPanel/AnomalyDetectionTab.tsx',
  'src/components/FunctionPanel/index.ts',
  'src/components/QueryResultsPanel/QueryResultsPanel.tsx',
  'src/components/QueryResultsPanel/QueryResultsPanel.css',
  'src/components/QueryResultsPanel/index.ts',
  'src/components/EnhancedInspector/InspectorPanel.tsx',
  'src/components/EnhancedInspector/InspectorPanel.css',
  'src/components/EnhancedInspector/index.ts',
  'src/components/EnhancedVisualization/VisualizationCanvas.tsx',
  'src/components/EnhancedVisualization/index.ts'
];

const baseDir = path.join(__dirname, 'web-timevis', 'frontend');

let allExist = true;

files.forEach(file => {
  const filePath = path.join(baseDir, file);
  const exists = fs.existsSync(filePath);
  const status = exists ? '✓' : '✗';
  const color = exists ? '\x1b[32m' : '\x1b[31m';
  
  console.log(`${color}${status}\x1b[0m ${file}`);
  
  if (!exists) {
    allExist = false;
  }
});

console.log('\n========================================');
if (allExist) {
  console.log('\x1b[32m✓ 所有文件都存在\x1b[0m');
  console.log('\n如果前端没有变化，请尝试:');
  console.log('1. 停止前端服务 (Ctrl+C)');
  console.log('2. 清理缓存: cd web-timevis/frontend && rmdir /s /q node_modules\\.cache');
  console.log('3. 重新启动: npm start');
  console.log('4. 硬刷新浏览器: Ctrl+Shift+R');
} else {
  console.log('\x1b[31m✗ 有文件缺失\x1b[0m');
}
console.log('========================================');
