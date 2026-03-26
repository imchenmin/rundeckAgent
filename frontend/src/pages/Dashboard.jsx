import { useState, useEffect, useCallback, useRef } from 'react'
import {
  Row, Col, Select, Segmented, Space, Spin, Empty, Modal, Tag, Badge, message,
} from 'antd'
import {
  CheckCircleFilled, CloseCircleFilled, SyncOutlined, FileTextOutlined,
  ExclamationCircleFilled, ReloadOutlined, ClockCircleOutlined, UserOutlined,
} from '@ant-design/icons'
import { executions as api, connectWebSocket } from '../services/api'
import { speakAlert, playAlertSound } from '../services/voice'

export default function Dashboard() {
  const [items, setItems] = useState([])
  const [stats, setStats] = useState({ total_today: 0, succeeded_today: 0, failed_today: 0, alert_count: 0 })
  const [loading, setLoading] = useState(false)
  const [filter, setFilter] = useState({ project: null, status: null, days: 1 })
  const [projects, setProjects] = useState([])
  const [logModal, setLogModal] = useState({ open: false, loading: false, log: '', title: '' })
  const wsCleanup = useRef(null)

  // ─── Load data ──────────────────────────────────────────────────
  const loadData = useCallback(async () => {
    setLoading(true)
    try {
      const [execRes, statsRes] = await Promise.all([
        api.list({ ...filter, limit: 100 }),
        api.stats(),
      ])
      setItems(execRes.items || [])
      setStats(statsRes)
    } catch (err) {
      console.error('Load data error:', err)
    } finally {
      setLoading(false)
    }
  }, [filter])

  const loadProjects = useCallback(async () => {
    try {
      const data = await api.listProjects()
      setProjects(data)
    } catch {
      // RunDeck may not be reachable
    }
  }, [])

  useEffect(() => {
    loadData()
    loadProjects()
  }, [loadData, loadProjects])

  // ─── WebSocket ──────────────────────────────────────────────────
  useEffect(() => {
    wsCleanup.current = connectWebSocket((data) => {
      if (data.type === 'execution_update') {
        // Prepend to feed
        loadData()
        // Alert if needed
        if (data.status === 'alert' || data.status === 'failed') {
          playAlertSound()
          speakAlert(`告警：${data.project} 的 ${data.job_name} 执行异常`)
          message.error({
            content: `⚠️ ${data.project} / ${data.job_name} — ${data.alert_reason || '执行异常'}`,
            duration: 8,
          })
        }
      }
    })
    return () => wsCleanup.current?.()
  }, [loadData])

  // ─── Log viewer ─────────────────────────────────────────────────
  const viewLog = async (item) => {
    setLogModal({ open: true, loading: true, log: '', title: `${item.project} / ${item.job_name}` })
    try {
      const data = await api.getLog(item.id)
      setLogModal(prev => ({ ...prev, loading: false, log: data.log || '无日志内容' }))
    } catch (err) {
      setLogModal(prev => ({ ...prev, loading: false, log: `加载失败: ${err.message}` }))
    }
  }

  // ─── Status icon ────────────────────────────────────────────────
  const StatusIcon = ({ status }) => {
    const map = {
      succeeded: { icon: <CheckCircleFilled />, cls: 'succeeded' },
      failed: { icon: <CloseCircleFilled />, cls: 'failed' },
      alert: { icon: <ExclamationCircleFilled />, cls: 'alert' },
      running: { icon: <SyncOutlined spin />, cls: 'running' },
    }
    const s = map[status] || map.failed
    return <div className={`feed-status-icon ${s.cls}`}>{s.icon}</div>
  }

  const formatTime = (ts) => {
    if (!ts) return '--'
    const d = new Date(ts)
    return d.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
  }

  const statusLabel = (status) => {
    const map = { succeeded: '成功', failed: '失败', alert: '异常' }
    return map[status] || status
  }

  const statusColor = (status) => {
    const map = { succeeded: '#22c55e', failed: '#ef4444', alert: '#ef4444' }
    return map[status] || '#94a3b8'
  }

  return (
    <div>
      {/* ─── Stats Cards ─────────────────────────────────────────── */}
      <Row gutter={16} style={{ marginBottom: 24 }}>
        <Col span={6}>
          <div className="stat-card" onClick={() => setFilter(prev => ({ ...prev, status: null }))}>
            <div className="stat-value" style={{ color: '#a5b4fc' }}>{stats.total_today}</div>
            <div className="stat-label">今日执行</div>
          </div>
        </Col>
        <Col span={6}>
          <div className="stat-card" onClick={() => setFilter(prev => ({ ...prev, status: 'succeeded' }))}>
            <div className="stat-value" style={{ color: '#22c55e' }}>{stats.succeeded_today}</div>
            <div className="stat-label">成功</div>
          </div>
        </Col>
        <Col span={6}>
          <div className="stat-card" onClick={() => setFilter(prev => ({ ...prev, status: 'failed' }))}>
            <div className="stat-value" style={{ color: '#ef4444' }}>{stats.failed_today}</div>
            <div className="stat-label">失败</div>
          </div>
        </Col>
        <Col span={6}>
          <div className="stat-card" onClick={() => setFilter(prev => ({ ...prev, status: 'alert' }))}>
            <Badge count={stats.alert_count} overflowCount={99} className={stats.alert_count > 0 ? 'alert-badge-glow' : ''}>
              <div className="stat-value" style={{ color: '#f59e0b' }}>{stats.alert_count}</div>
            </Badge>
            <div className="stat-label">待处理告警</div>
          </div>
        </Col>
      </Row>

      {/* ─── Filters ─────────────────────────────────────────────── */}
      <div className="filters-bar">
        <Select
          placeholder="全部项目"
          allowClear
          style={{ width: 180 }}
          value={filter.project}
          onChange={(v) => setFilter(prev => ({ ...prev, project: v }))}
          options={projects.map(p => ({ label: p.name, value: p.name }))}
        />
        <Segmented
          options={[
            { label: '全部', value: null },
            { label: '异常', value: 'alert' },
            { label: '失败', value: 'failed' },
            { label: '成功', value: 'succeeded' },
          ]}
          value={filter.status}
          onChange={(v) => setFilter(prev => ({ ...prev, status: v }))}
        />
        <Select
          style={{ width: 120 }}
          value={filter.days}
          onChange={(v) => setFilter(prev => ({ ...prev, days: v }))}
          options={[
            { label: '今天', value: 1 },
            { label: '近 3 天', value: 3 },
            { label: '近 7 天', value: 7 },
          ]}
        />
        <div style={{ marginLeft: 'auto' }}>
          <ReloadOutlined
            style={{ fontSize: 16, color: '#6366f1', cursor: 'pointer' }}
            onClick={loadData}
            spin={loading}
          />
        </div>
      </div>

      {/* ─── Feed ────────────────────────────────────────────────── */}
      <Spin spinning={loading}>
        {items.length === 0 ? (
          <Empty
            image={Empty.PRESENTED_IMAGE_SIMPLE}
            description="暂无执行记录"
            style={{ marginTop: 60 }}
          />
        ) : (
          <div className="feed-container">
            {items.map((item) => (
              <div
                key={item.id}
                className={`feed-item ${item.status}`}
                onClick={() => viewLog(item)}
              >
                <StatusIcon status={item.status} />
                <div className="feed-body">
                  <div className="feed-header">
                    <div>
                      <span className="feed-project">{item.project}</span>
                      <span style={{ color: '#475569', margin: '0 6px' }}>/</span>
                      <span className="feed-title">{item.job_name}</span>
                    </div>
                    <span className="feed-time">
                      <ClockCircleOutlined style={{ marginRight: 4 }} />
                      {formatTime(item.created_at)}
                    </span>
                  </div>
                  <div className="feed-detail">
                    <Space size={12}>
                      <Tag color={statusColor(item.status)} style={{ borderRadius: 6 }}>
                        {statusLabel(item.status)}
                      </Tag>
                      {item.operator && (
                        <span style={{ color: '#64748b', fontSize: 12 }}>
                          <UserOutlined style={{ marginRight: 4 }} />
                          {item.operator}
                        </span>
                      )}
                    </Space>
                  </div>
                  {item.alert_reason && (
                    <div className="feed-alert-reason">
                      {item.alert_reason}
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </Spin>

      {/* ─── Log Modal ───────────────────────────────────────────── */}
      <Modal
        title={
          <Space>
            <FileTextOutlined />
            {logModal.title}
          </Space>
        }
        open={logModal.open}
        onCancel={() => setLogModal(prev => ({ ...prev, open: false }))}
        footer={null}
        width={800}
        styles={{
          body: { padding: 0 },
          content: { background: '#141726', border: '1px solid #2a2f45' },
          header: { background: '#141726', borderBottom: '1px solid #2a2f45' },
        }}
      >
        {logModal.loading ? (
          <div style={{ textAlign: 'center', padding: 40 }}>
            <Spin tip="加载日志中..." />
          </div>
        ) : (
          <div className="log-content">{logModal.log}</div>
        )}
      </Modal>
    </div>
  )
}
