import { useState, useEffect, useCallback } from 'react'
import {
  Card, Button, Input, Select, Table, Space, Tag, Popconfirm, message, Form, Modal, Result, Spin,
} from 'antd'
import {
  ApiOutlined, PlusOutlined, DeleteOutlined, CheckCircleFilled, CloseCircleFilled,
} from '@ant-design/icons'
import { fingerprints as fpApi, settings as settingsApi } from '../services/api'

export default function Settings() {
  // ─── Connection Test ────────────────────────────────────────────
  const [connStatus, setConnStatus] = useState(null) // null | 'loading' | 'ok' | 'error'
  const [connDetail, setConnDetail] = useState('')

  const testConnection = async () => {
    setConnStatus('loading')
    try {
      const res = await settingsApi.testConnection()
      if (res.status === 'ok') {
        setConnStatus('ok')
        setConnDetail(`已连接，发现 ${res.project_count} 个项目：${res.projects.join(', ')}`)
      } else {
        setConnStatus('error')
        setConnDetail(res.detail || '连接失败')
      }
    } catch (err) {
      setConnStatus('error')
      setConnDetail(err.message)
    }
  }

  // ─── Fingerprints ──────────────────────────────────────────────
  const [fps, setFps] = useState([])
  const [fpsLoading, setFpsLoading] = useState(false)
  const [createModal, setCreateModal] = useState(false)
  const [form] = Form.useForm()

  const loadFingerprints = useCallback(async () => {
    setFpsLoading(true)
    try {
      const data = await fpApi.list()
      setFps(data)
    } catch (err) {
      console.error(err)
    } finally {
      setFpsLoading(false)
    }
  }, [])

  useEffect(() => { loadFingerprints() }, [loadFingerprints])

  const handleCreate = async (values) => {
    try {
      await fpApi.create(values)
      message.success('指纹模板已创建')
      setCreateModal(false)
      form.resetFields()
      loadFingerprints()
    } catch (err) {
      message.error(`创建失败: ${err.message}`)
    }
  }

  const handleDelete = async (id) => {
    try {
      await fpApi.delete(id)
      message.success('已删除')
      loadFingerprints()
    } catch (err) {
      message.error(`删除失败: ${err.message}`)
    }
  }

  const columns = [
    {
      title: 'Job ID',
      dataIndex: 'job_id',
      width: 200,
      ellipsis: true,
      render: (v) => <span style={{ fontFamily: 'monospace', fontSize: 12 }}>{v}</span>,
    },
    {
      title: 'Job 名称',
      dataIndex: 'job_name',
      width: 180,
      ellipsis: true,
    },
    {
      title: '类型',
      dataIndex: 'pattern_type',
      width: 100,
      render: (v) => (
        <Tag color={v === 'normal' ? '#22c55e' : '#ef4444'} style={{ borderRadius: 6 }}>
          {v === 'normal' ? '正常' : '异常'}
        </Tag>
      ),
    },
    {
      title: '模式 (正则/关键词)',
      dataIndex: 'pattern',
      ellipsis: true,
      render: (v) => <code style={{ fontSize: 12, color: '#a5b4fc' }}>{v}</code>,
    },
    {
      title: '描述',
      dataIndex: 'description',
      ellipsis: true,
    },
    {
      title: '操作',
      width: 80,
      render: (_, record) => (
        <Popconfirm title="确认删除？" onConfirm={() => handleDelete(record.id)}>
          <Button type="text" danger icon={<DeleteOutlined />} size="small" />
        </Popconfirm>
      ),
    },
  ]

  return (
    <div style={{ maxWidth: 1000, margin: '0 auto' }}>
      {/* ─── Connection ─────────────────────────────────────────── */}
      <Card
        title={<><ApiOutlined /> RunDeck 连接</>}
        style={{ marginBottom: 24 }}
        styles={{ body: { padding: 20 } }}
      >
        <Space direction="vertical" style={{ width: '100%' }}>
          <Button
            type="primary"
            onClick={testConnection}
            loading={connStatus === 'loading'}
          >
            测试连接
          </Button>
          {connStatus === 'ok' && (
            <Result
              status="success"
              title="连接成功"
              subTitle={connDetail}
              style={{ padding: '12px 0' }}
            />
          )}
          {connStatus === 'error' && (
            <Result
              status="error"
              title="连接失败"
              subTitle={connDetail}
              style={{ padding: '12px 0' }}
            />
          )}
        </Space>
      </Card>

      {/* ─── Fingerprints ───────────────────────────────────────── */}
      <Card
        title="📍 日志指纹模板"
        extra={
          <Button
            type="primary"
            icon={<PlusOutlined />}
            onClick={() => setCreateModal(true)}
          >
            新建指纹
          </Button>
        }
        styles={{ body: { padding: 0 } }}
      >
        <Table
          dataSource={fps}
          columns={columns}
          rowKey="id"
          loading={fpsLoading}
          pagination={{ pageSize: 10 }}
          size="small"
          locale={{ emptyText: '暂无指纹模板，请点击"新建指纹"创建' }}
        />
      </Card>

      {/* ─── Create Modal ───────────────────────────────────────── */}
      <Modal
        title="新建日志指纹模板"
        open={createModal}
        onCancel={() => setCreateModal(false)}
        onOk={() => form.submit()}
        okText="创建"
        cancelText="取消"
        styles={{
          content: { background: '#141726', border: '1px solid #2a2f45' },
          header: { background: '#141726', borderBottom: '1px solid #2a2f45' },
        }}
      >
        <Form
          form={form}
          layout="vertical"
          onFinish={handleCreate}
          style={{ marginTop: 16 }}
        >
          <Form.Item name="job_id" label="Job ID" rules={[{ required: true }]}>
            <Input placeholder="RunDeck Job UUID" />
          </Form.Item>
          <Form.Item name="job_name" label="Job 名称">
            <Input placeholder="便于识别的名称" />
          </Form.Item>
          <Form.Item name="pattern_type" label="类型" rules={[{ required: true }]}>
            <Select options={[
              { label: '正常模式', value: 'normal' },
              { label: '异常模式', value: 'abnormal' },
            ]} />
          </Form.Item>
          <Form.Item
            name="pattern"
            label="匹配模式"
            rules={[{ required: true }]}
            extra="支持正则表达式或关键词"
          >
            <Input.TextArea rows={3} placeholder="例: ERROR|Exception|timeout" />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={2} placeholder="描述这个指纹的用途" />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  )
}
