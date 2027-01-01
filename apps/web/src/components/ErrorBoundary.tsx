import { AlertTriangle, RotateCw } from 'lucide-react';
import { Component, type ErrorInfo, type ReactNode } from 'react';

interface ErrorBoundaryProps {
  children: ReactNode;
}

interface ErrorBoundaryState {
  hasError: boolean;
  message: string;
}

export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  state: ErrorBoundaryState = { hasError: false, message: '' };

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { hasError: true, message: error.message || '页面渲染遇到异常' };
  }

  componentDidCatch(_error: Error, _info: ErrorInfo) {
    // 已由状态捕获并呈现恢复界面
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="min-h-screen w-full bg-[#F6F5FC] flex items-center justify-center p-6">
          <div className="max-w-[420px] w-full rounded-[24px] bg-white border border-black/[0.08] p-6 text-center space-y-4 shadow-sm">
            <div className="w-12 h-12 rounded-2xl bg-[#FFF4ED] text-[#EA580C] mx-auto flex items-center justify-center">
              <AlertTriangle className="w-6 h-6" />
            </div>
            <div className="space-y-1">
              <h2 className="text-[16px] font-semibold text-[#1D1D1F]">界面状态已保护性中断</h2>
              <p className="text-[12px] text-[#6E6E73] break-words">{this.state.message}</p>
            </div>
            <button
              type="button"
              onClick={() => {
                this.setState({ hasError: false, message: '' });
                window.location.reload();
              }}
              className="h-10 px-5 rounded-xl bg-[#1D1D1F] hover:bg-black text-white text-[13px] font-semibold inline-flex items-center gap-2 cursor-pointer"
            >
              <RotateCw className="w-3.5 h-3.5" />
              <span>刷新恢复工作台</span>
            </button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}
