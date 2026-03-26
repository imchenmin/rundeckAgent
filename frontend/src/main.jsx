import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import { ConfigProvider, theme } from 'antd'
import zhCN from 'antd/locale/zh_CN'
import App from './App'
import './index.css'

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <BrowserRouter>
      <ConfigProvider
        locale={zhCN}
        theme={{
          algorithm: theme.darkAlgorithm,
          token: {
            colorPrimary: '#6366f1',
            colorBgContainer: '#141726',
            colorBgElevated: '#1a1f36',
            colorBgLayout: '#0d1017',
            colorBorder: '#2a2f45',
            colorText: '#e2e8f0',
            colorTextSecondary: '#94a3b8',
            borderRadius: 10,
            fontFamily: "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif",
          },
          components: {
            Layout: {
              headerBg: '#141726',
              siderBg: '#141726',
              bodyBg: '#0d1017',
            },
            Card: {
              colorBgContainer: '#141726',
            },
            Table: {
              colorBgContainer: '#141726',
            },
          },
        }}
      >
        <App />
      </ConfigProvider>
    </BrowserRouter>
  </React.StrictMode>
)
