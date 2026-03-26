import { useState } from 'react'
import { useNavigate, useLocation } from 'react-router-dom'
import { Layout, Badge, Switch, Tooltip } from 'antd'
import {
  DashboardOutlined,
  SettingOutlined,
  SoundOutlined,
  BellOutlined,
  ThunderboltOutlined,
} from '@ant-design/icons'
import { isVoiceAlertEnabled, setVoiceAlertEnabled } from '../services/voice'

const { Header, Content } = Layout

export default function AppLayout({ children }) {
  const navigate = useNavigate()
  const location = useLocation()
  const [voiceOn, setVoiceOn] = useState(isVoiceAlertEnabled())

  const handleVoiceToggle = (checked) => {
    setVoiceOn(checked)
    setVoiceAlertEnabled(checked)
  }

  const navItems = [
    { key: '/', label: '监控看板', icon: <DashboardOutlined /> },
    { key: '/settings', label: '设置', icon: <SettingOutlined /> },
  ]

  return (
    <Layout className="app-layout">
      <Header className="app-header">
        <div className="app-logo" onClick={() => navigate('/')} style={{ cursor: 'pointer' }}>
          <div className="app-logo-icon">
            <ThunderboltOutlined style={{ color: '#fff' }} />
          </div>
          <span className="app-logo-text">RunDeck Agent</span>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: 24 }}>
          {navItems.map((item) => (
            <div
              key={item.key}
              onClick={() => navigate(item.key)}
              style={{
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                gap: 6,
                padding: '6px 12px',
                borderRadius: 8,
                fontSize: 14,
                fontWeight: 500,
                color: location.pathname === item.key ? '#a5b4fc' : '#94a3b8',
                background: location.pathname === item.key ? 'rgba(99, 102, 241, 0.12)' : 'transparent',
                transition: 'all 0.2s ease',
              }}
            >
              {item.icon}
              {item.label}
            </div>
          ))}
        </div>

        <div className="app-header-right">
          <Tooltip title={voiceOn ? '语音告警已开启' : '语音告警已关闭'}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
              <SoundOutlined style={{ color: voiceOn ? '#6366f1' : '#64748b' }} />
              <Switch
                size="small"
                checked={voiceOn}
                onChange={handleVoiceToggle}
              />
            </div>
          </Tooltip>
          <Badge count={0} overflowCount={99}>
            <BellOutlined style={{ fontSize: 18, color: '#94a3b8', cursor: 'pointer' }} />
          </Badge>
        </div>
      </Header>

      <Content className="app-content">
        {children}
      </Content>
    </Layout>
  )
}
