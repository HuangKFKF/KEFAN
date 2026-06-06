#!/usr/bin/env python3
"""
简单的HTTP服务器来提供演示页面
"""
import http.server
import socketserver
import webbrowser
import os
import sys

def main():
    """启动演示服务器"""
    PORT = 3000
    
    print("🌐 启动Time-Travelling Visualization演示服务器")
    print("=" * 60)
    print(f"📁 演示页面: http://localhost:{PORT}/api-demo.html")
    print(f"🔗 后端API: http://localhost:8001")
    print("-" * 60)
    print("按 Ctrl+C 停止服务器")
    print()
    
    # 切换到项目目录
    os.chdir(os.path.dirname(__file__))
    
    try:
        with socketserver.TCPServer(("", PORT), http.server.SimpleHTTPRequestHandler) as httpd:
            print(f"✅ 服务器启动成功，监听端口 {PORT}")
            
            # 自动打开浏览器
            try:
                webbrowser.open(f'http://localhost:{PORT}/api-demo.html')
                print("🌐 已自动打开浏览器")
            except:
                print("⚠️ 无法自动打开浏览器，请手动访问上述地址")
            
            print()
            httpd.serve_forever()
            
    except KeyboardInterrupt:
        print("\n\n✅ 演示服务器已停止")
    except Exception as e:
        print(f"\n❌ 启动服务器失败: {e}")
        return 1
    
    return 0

if __name__ == "__main__":
    sys.exit(main())