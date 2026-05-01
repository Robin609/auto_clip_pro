import React, { useState, useEffect } from 'react'
import { Layout, Card, Form, Input, Button, Typography, Space, Alert, Divider, Row, Col, Tabs, message, Select, Tag, Modal, Popconfirm, List } from 'antd'
import { KeyOutlined, SaveOutlined, ApiOutlined, SettingOutlined, InfoCircleOutlined, UserOutlined, RobotOutlined, FolderOpenOutlined, PlusOutlined, DeleteOutlined, CheckCircleFilled, SwapOutlined } from '@ant-design/icons'
import { settingsApi } from '../services/api'
import BilibiliManager from '../components/BilibiliManager'
import './SettingsPage.css'

const { Content } = Layout
const { Title, Text, Paragraph } = Typography
const { TabPane } = Tabs

interface SavedProfile {
  id: string
  name: string
  llm_provider: string
  api_key: string
  model_name: string
  base_url: string
}

const SettingsPage: React.FC = () => {
  const [form] = Form.useForm()
  const [loading, setLoading] = useState(false)
  const [showBilibiliManager, setShowBilibiliManager] = useState(false)
  const [availableModels, setAvailableModels] = useState<any>({})
  const [currentProvider, setCurrentProvider] = useState<any>({})
  const [selectedProvider, setSelectedProvider] = useState('dashscope')

  // 配置档案相关
  const [savedProfiles, setSavedProfiles] = useState<SavedProfile[]>([])
  const [activeProfileId, setActiveProfileId] = useState('')
  const [saveProfileModalVisible, setSaveProfileModalVisible] = useState(false)
  const [newProfileName, setNewProfileName] = useState('')

  // 提供商配置
  const providerConfig = {
    dashscope: {
      name: '阿里通义千问',
      icon: <RobotOutlined />,
      color: '#1890ff',
      description: '阿里云通义千问大模型服务',
      apiKeyField: 'dashscope_api_key',
      placeholder: '请输入通义千问API密钥',
      defaultBaseUrl: ''
    },
    openai: {
      name: 'OpenAI',
      icon: <RobotOutlined />,
      color: '#52c41a',
      description: 'OpenAI GPT系列模型',
      apiKeyField: 'openai_api_key',
      placeholder: '请输入OpenAI API密钥',
      defaultBaseUrl: 'https://api.openai.com/v1'
    },
    gemini: {
      name: 'Google Gemini',
      icon: <RobotOutlined />,
      color: '#faad14',
      description: 'Google Gemini大模型',
      apiKeyField: 'gemini_api_key',
      placeholder: '请输入Gemini API密钥',
      defaultBaseUrl: ''
    },
    siliconflow: {
      name: '硅基流动',
      icon: <RobotOutlined />,
      color: '#722ed1',
      description: '硅基流动模型服务',
      apiKeyField: 'siliconflow_api_key',
      placeholder: '请输入硅基流动API密钥',
      defaultBaseUrl: 'https://api.siliconflow.cn/v1'
    }
  }

  // 加载数据
  useEffect(() => {
    loadData()
  }, [])

  const loadData = async () => {
    try {
      const [settings, models, provider, profilesData] = await Promise.all([
        settingsApi.getSettings(),
        settingsApi.getAvailableModels(),
        settingsApi.getCurrentProvider(),
        settingsApi.getSavedProfiles()
      ])

      setAvailableModels(models)
      setCurrentProvider(provider)
      setSelectedProvider(settings.llm_provider || 'dashscope')
      setSavedProfiles(profilesData.profiles || [])
      setActiveProfileId(profilesData.active_profile_id || '')

      // 设置表单初始值
      form.setFieldsValue(settings)
    } catch (error) {
      console.error('加载数据失败:', error)
    }
  }

  // 保存配置（直接保存当前表单到 settings，不影响档案）
  const handleSave = async (values: any) => {
    try {
      setLoading(true)
      await settingsApi.updateSettings(values)
      message.success('配置保存成功！')
      await loadData()
    } catch (error: any) {
      message.error('保存失败: ' + (error.message || '未知错误'))
    } finally {
      setLoading(false)
    }
  }

  // 测试API密钥
  const handleTestApiKey = async () => {
    const apiKey = form.getFieldValue(providerConfig[selectedProvider as keyof typeof providerConfig].apiKeyField)
    const modelName = form.getFieldValue('model_name')

    if (!apiKey) {
      message.error('请先输入API密钥')
      return
    }

    if (!modelName) {
      message.error('请先选择模型')
      return
    }

    try {
      setLoading(true)
      const result = await settingsApi.testApiKey(selectedProvider, apiKey, modelName)
      if (result.success) {
        message.success('API密钥测试成功！')
      } else {
        message.error('API密钥测试失败: ' + (result.error || '未知错误'))
      }
    } catch (error: any) {
      message.error('测试失败: ' + (error.message || '未知错误'))
    } finally {
      setLoading(false)
    }
  }

  // 提供商切换
  const handleProviderChange = (newProvider: string) => {
    setSelectedProvider(newProvider)
    form.setFieldsValue({
      llm_provider: newProvider,
    })
  }

  // 保存当前配置为新档案
  const handleSaveAsProfile = async () => {
    const name = newProfileName.trim()
    if (!name) {
      message.error('请输入档案名称')
      return
    }

    const currentConfig = providerConfig[selectedProvider as keyof typeof providerConfig]
    const apiKey = form.getFieldValue(currentConfig.apiKeyField)
    const modelName = form.getFieldValue('model_name')
    const baseUrl = form.getFieldValue('base_url') || ''

    if (!apiKey) {
      message.error('请先填写API密钥')
      return
    }
    if (!modelName) {
      message.error('请先选择模型')
      return
    }

    try {
      setLoading(true)
      await settingsApi.saveProfile({
        profile_name: name,
        llm_provider: selectedProvider,
        api_key: apiKey,
        model_name: modelName,
        base_url: baseUrl
      })
      message.success(`配置档案 "${name}" 已保存`)
      setSaveProfileModalVisible(false)
      setNewProfileName('')
      await loadData()
    } catch (error: any) {
      message.error('保存档案失败: ' + (error.message || '未知错误'))
    } finally {
      setLoading(false)
    }
  }

  // 应用配置档案
  const handleApplyProfile = async (profileId: string) => {
    try {
      setLoading(true)
      const result = await settingsApi.applyProfile(profileId)
      message.success(`已切换到配置: ${result.message || '成功'}`)
      await loadData()
    } catch (error: any) {
      message.error('切换配置失败: ' + (error.message || '未知错误'))
    } finally {
      setLoading(false)
    }
  }

  // 删除配置档案
  const handleDeleteProfile = async (profileId: string) => {
    try {
      await settingsApi.deleteProfile(profileId)
      message.success('配置档案已删除')
      await loadData()
    } catch (error: any) {
      message.error('删除失败: ' + (error.message || '未知错误'))
    }
  }

  // 获取档案的提供商显示名称
  const getProviderName = (providerKey: string) => {
    return (providerConfig as any)[providerKey]?.name || providerKey
  }

  return (
    <Content className="settings-page">
      <div className="settings-container">
        <Title level={2} className="settings-title">
          <SettingOutlined /> 系统设置
        </Title>

        <Tabs defaultActiveKey="api" className="settings-tabs">
          <TabPane tab="AI 模型配置" key="api">

            {/* 配置档案卡片 */}
            <Card title={
              <Space>
                <SwapOutlined />
                <span>配置档案</span>
              </Space>
            } className="settings-card" style={{ marginBottom: 16 }}>
              <Alert
                message="保存常用配置为档案，一键切换，无需重复输入"
                type="info"
                showIcon
                style={{ marginBottom: 16 }}
              />

              {savedProfiles.length > 0 ? (
                <List
                  dataSource={savedProfiles}
                  renderItem={(profile) => {
                    const isActive = profile.id === activeProfileId
                    return (
                      <List.Item
                        key={profile.id}
                        actions={[
                          <Button
                            key="apply"
                            type={isActive ? 'primary' : 'default'}
                            size="small"
                            icon={isActive ? <CheckCircleFilled /> : <SwapOutlined />}
                            disabled={isActive}
                            onClick={() => handleApplyProfile(profile.id)}
                          >
                            {isActive ? '使用中' : '切换'}
                          </Button>,
                          <Popconfirm
                            key="delete"
                            title="确定删除此配置档案？"
                            onConfirm={() => handleDeleteProfile(profile.id)}
                            okText="删除"
                            cancelText="取消"
                          >
                            <Button
                              size="small"
                              danger
                              icon={<DeleteOutlined />}
                            />
                          </Popconfirm>
                        ]}
                        style={{
                          padding: '12px 16px',
                          borderRadius: 8,
                          marginBottom: 8,
                          background: isActive ? 'rgba(24, 144, 255, 0.1)' : 'rgba(255,255,255,0.03)',
                          border: isActive ? '1px solid #1890ff' : '1px solid #404040'
                        }}
                      >
                        <List.Item.Meta
                          title={
                            <Space>
                              <span style={{ color: '#fff', fontWeight: isActive ? 600 : 400 }}>{profile.name}</span>
                              {isActive && <Tag color="blue">当前</Tag>}
                            </Space>
                          }
                          description={
                            <Space size={4} wrap>
                              <Tag color={(providerConfig as any)[profile.llm_provider]?.color || '#666'}>
                                {getProviderName(profile.llm_provider)}
                              </Tag>
                              <Tag>{profile.model_name}</Tag>
                              {profile.base_url && (
                                <Text type="secondary" style={{ fontSize: 12, color: '#888' }}>
                                  {profile.base_url}
                                </Text>
                              )}
                            </Space>
                          }
                        />
                      </List.Item>
                    )
                  }}
                />
              ) : (
                <div style={{ textAlign: 'center', padding: '20px 0', color: '#888' }}>
                  暂无保存的配置档案，配置好模型后点击下方按钮保存
                </div>
              )}

              <div style={{ marginTop: 12 }}>
                <Button
                  type="dashed"
                  icon={<PlusOutlined />}
                  onClick={() => setSaveProfileModalVisible(true)}
                  block
                >
                  保存当前配置为新档案
                </Button>
              </div>
            </Card>

            {/* 模型配置卡片 */}
            <Card title="AI 模型配置" className="settings-card">
              <Form
                form={form}
                layout="vertical"
                className="settings-form"
                onFinish={handleSave}
                initialValues={{
                  llm_provider: 'dashscope',
                  model_name: 'qwen-plus',
                  base_url: '',
                  chunk_size: 5000,
                  min_score_threshold: 0.7,
                  max_clips_per_collection: 5,
                  export_base_dir: ''
                }}
              >
                {/* 当前提供商状态 */}
                {currentProvider.available && (
                  <Alert
                    message={`当前使用: ${currentProvider.display_name} - ${currentProvider.model}`}
                    type="success"
                    showIcon
                    style={{ marginBottom: 24 }}
                  />
                )}

                {/* 提供商选择 */}
                <Form.Item
                  label="选择AI模型提供商"
                  name="llm_provider"
                  className="form-item"
                  rules={[{ required: true, message: '请选择AI模型提供商' }]}
                >
                  <Select
                    value={selectedProvider}
                    onChange={handleProviderChange}
                    className="settings-input"
                    placeholder="请选择AI模型提供商"
                  >
                    {Object.entries(providerConfig).map(([key, config]) => (
                      <Select.Option key={key} value={key}>
                        <Space>
                          <span style={{ color: config.color }}>{config.icon}</span>
                          <span>{config.name}</span>
                        </Space>
                      </Select.Option>
                    ))}
                  </Select>
                </Form.Item>

                {/* 动态API密钥输入 */}
                <Form.Item
                  label={`${providerConfig[selectedProvider as keyof typeof providerConfig].name} API Key`}
                  name={providerConfig[selectedProvider as keyof typeof providerConfig].apiKeyField}
                  className="form-item"
                  rules={[
                    { required: true, message: '请输入API密钥' },
                    { min: 10, message: 'API密钥长度不能少于10位' }
                  ]}
                >
                  <Input.Password
                    placeholder={providerConfig[selectedProvider as keyof typeof providerConfig].placeholder}
                    prefix={<KeyOutlined />}
                    className="settings-input"
                  />
                </Form.Item>

                {/* Base URL */}
                <Form.Item
                  label="API Base URL"
                  name="base_url"
                  className="form-item"
                  extra={providerConfig[selectedProvider as keyof typeof providerConfig].defaultBaseUrl
                    ? `默认: ${providerConfig[selectedProvider as keyof typeof providerConfig].defaultBaseUrl}`
                    : '此提供商使用内置SDK，无需配置 Base URL'
                  }
                >
                  <Input
                    placeholder={providerConfig[selectedProvider as keyof typeof providerConfig].defaultBaseUrl || '无需配置'}
                    className="settings-input"
                    prefix={<ApiOutlined />}
                    allowClear
                  />
                </Form.Item>

                {/* 模型选择 */}
                <Form.Item
                  label="选择模型"
                  name="model_name"
                  className="form-item"
                  rules={[{ required: true, message: '请选择模型' }]}
                >
                  <Select
                    className="settings-input"
                    placeholder="请选择模型"
                    showSearch
                    filterOption={(input, option) => {
                      const label = option?.label as string || ''
                      return label.toLowerCase().includes(input.toLowerCase())
                    }}
                    options={availableModels[selectedProvider]?.map((model: any) => ({
                      value: model.name,
                      label: `${model.display_name} (最大${model.max_tokens} tokens)`
                    }))}
                  />
                </Form.Item>

                <Form.Item className="form-item">
                  <Space>
                    <Button
                      type="default"
                      icon={<ApiOutlined />}
                      className="test-button"
                      onClick={handleTestApiKey}
                      loading={loading}
                    >
                      测试连接
                    </Button>
                  </Space>
                </Form.Item>

                <Divider className="settings-divider" />

                <Title level={4} className="section-title">模型配置</Title>

                <Row gutter={16}>
                  <Col span={12}>
                    <Form.Item
                      label="模型名称"
                      name="model_name"
                      className="form-item"
                    >
                      <Input placeholder="qwen-plus" className="settings-input" />
                    </Form.Item>
                  </Col>
                  <Col span={12}>
                    <Form.Item
                      label="文本分块大小"
                      name="chunk_size"
                      className="form-item"
                    >
                      <Input
                        type="number"
                        placeholder="5000"
                        addonAfter="字符"
                        className="settings-input"
                      />
                    </Form.Item>
                  </Col>
                </Row>

                <Row gutter={16}>
                  <Col span={12}>
                    <Form.Item
                      label="最低评分阈值"
                      name="min_score_threshold"
                      className="form-item"
                    >
                      <Input
                        type="number"
                        step="0.1"
                        min="0"
                        max="1"
                        placeholder="0.7"
                        className="settings-input"
                      />
                    </Form.Item>
                  </Col>
                  <Col span={12}>
                    <Form.Item
                      label="每个合集最大切片数"
                      name="max_clips_per_collection"
                      className="form-item"
                    >
                      <Input
                        type="number"
                        placeholder="5"
                        addonAfter="个"
                        className="settings-input"
                      />
                    </Form.Item>
                  </Col>
                </Row>

                <Divider className="settings-divider" />

                <Title level={4} className="section-title">
                  <FolderOpenOutlined style={{ marginRight: '8px' }} />
                  导出配置
                </Title>

                <Form.Item
                  label="视频导出路径"
                  name="export_base_dir"
                  className="form-item"
                  extra="配置后，处理完成的切片视频会自动复制到该目录下的项目子文件夹中"
                >
                  <Input
                    placeholder="例如: D:\Videos\Clips 或留空不自动导出"
                    className="settings-input"
                    prefix={<FolderOpenOutlined style={{ color: '#8c8c8c' }} />}
                  />
                </Form.Item>

                <Form.Item className="form-item">
                  <Space>
                    <Button
                      type="primary"
                      htmlType="submit"
                      icon={<SaveOutlined />}
                      size="large"
                      className="save-button"
                      loading={loading}
                    >
                      保存配置
                    </Button>
                    <Button
                      type="dashed"
                      icon={<PlusOutlined />}
                      size="large"
                      onClick={() => setSaveProfileModalVisible(true)}
                    >
                      保存为档案
                    </Button>
                  </Space>
                </Form.Item>
              </Form>
            </Card>

            <Card title="使用说明" className="settings-card">
              <Space direction="vertical" size="large" className="instructions-space">
                <div className="instruction-item">
                  <Title level={5} className="instruction-title">
                    <InfoCircleOutlined /> 1. 配置档案
                  </Title>
                  <Paragraph className="instruction-text">
                    • 填写好提供商、API密钥、模型后，点击 <Text strong>"保存为档案"</Text> 可将当前配置保存为命名档案<br />
                    • 在顶部配置档案列表中，点击 <Text strong>"切换"</Text> 即可一键切换到已保存的配置<br />
                    • 切换配置后无需重新输入API密钥和模型信息
                  </Paragraph>
                </div>

                <div className="instruction-item">
                  <Title level={5} className="instruction-title">
                    <InfoCircleOutlined /> 2. 支持的提供商
                  </Title>
                  <Paragraph className="instruction-text">
                    • <Text strong>阿里通义千问</Text>：访问阿里云控制台获取API密钥<br />
                    • <Text strong>OpenAI</Text>：访问 platform.openai.com 获取API密钥<br />
                    • <Text strong>Google Gemini</Text>：访问 ai.google.dev 获取API密钥<br />
                    • <Text strong>硅基流动</Text>：访问 docs.siliconflow.cn 获取API密钥
                  </Paragraph>
                </div>

                <div className="instruction-item">
                  <Title level={5} className="instruction-title">
                    <InfoCircleOutlined /> 3. 配置参数说明
                  </Title>
                  <Paragraph className="instruction-text">
                    • <Text strong>文本分块大小</Text>：影响处理速度和精度，建议5000字符<br />
                    • <Text strong>评分阈值</Text>：只有高于此分数的片段才会被保留<br />
                    • <Text strong>合集切片数</Text>：控制每个主题合集包含的片段数量
                  </Paragraph>
                </div>
              </Space>
            </Card>
          </TabPane>

          <TabPane tab="B站管理" key="bilibili">
            <Card title="B站账号管理" className="settings-card">
              <div style={{ textAlign: 'center', padding: '40px 20px' }}>
                <div style={{ marginBottom: '24px' }}>
                  <UserOutlined style={{ fontSize: '48px', color: '#1890ff', marginBottom: '16px' }} />
                  <Title level={3} style={{ color: '#ffffff', margin: '0 0 8px 0' }}>
                    B站账号管理
                  </Title>
                  <Text type="secondary" style={{ color: '#b0b0b0', fontSize: '16px' }}>
                    管理您的B站账号，支持多账号切换和快速投稿
                  </Text>
                </div>

                <Space size="large">
                  <Button
                    type="primary"
                    size="large"
                    icon={<UserOutlined />}
                    onClick={() => message.info('开发中，敬请期待', 3)}
                    style={{
                      borderRadius: '8px',
                      background: 'linear-gradient(45deg, #1890ff, #36cfc9)',
                      border: 'none',
                      fontWeight: 500,
                      height: '48px',
                      padding: '0 32px',
                      fontSize: '16px'
                    }}
                  >
                    管理B站账号
                  </Button>
                </Space>

                <div style={{ marginTop: '32px', textAlign: 'left', maxWidth: '600px', margin: '32px auto 0' }}>
                  <Title level={4} style={{ color: '#ffffff', marginBottom: '16px' }}>
                    功能特点
                  </Title>
                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(250px, 1fr))', gap: '16px' }}>
                    <div style={{
                      padding: '16px',
                      background: 'rgba(255,255,255,0.05)',
                      borderRadius: '8px',
                      border: '1px solid #404040'
                    }}>
                      <Text strong style={{ color: '#1890ff' }}>多账号支持</Text>
                      <br />
                      <Text type="secondary" style={{ color: '#b0b0b0' }}>
                        支持添加多个B站账号，方便管理和切换
                      </Text>
                    </div>
                    <div style={{
                      padding: '16px',
                      background: 'rgba(255,255,255,0.05)',
                      borderRadius: '8px',
                      border: '1px solid #404040'
                    }}>
                      <Text strong style={{ color: '#52c41a' }}>安全登录</Text>
                      <br />
                      <Text type="secondary" style={{ color: '#b0b0b0' }}>
                        使用Cookie导入，避免风控，安全可靠
                      </Text>
                    </div>
                    <div style={{
                      padding: '16px',
                      background: 'rgba(255,255,255,0.05)',
                      borderRadius: '8px',
                      border: '1px solid #404040'
                    }}>
                      <Text strong style={{ color: '#faad14' }}>快速投稿</Text>
                      <br />
                      <Text type="secondary" style={{ color: '#b0b0b0' }}>
                        在切片详情页直接选择账号投稿，操作简单
                      </Text>
                    </div>
                    <div style={{
                      padding: '16px',
                      background: 'rgba(255,255,255,0.05)',
                      borderRadius: '8px',
                      border: '1px solid #404040'
                    }}>
                      <Text strong style={{ color: '#722ed1' }}>批量管理</Text>
                      <br />
                      <Text type="secondary" style={{ color: '#b0b0b0' }}>
                        支持批量上传多个切片，提高效率
                      </Text>
                    </div>
                  </div>
                </div>
              </div>
            </Card>
          </TabPane>
        </Tabs>

        {/* 保存配置档案弹窗 */}
        <Modal
          title="保存为新配置档案"
          open={saveProfileModalVisible}
          onOk={handleSaveAsProfile}
          onCancel={() => {
            setSaveProfileModalVisible(false)
            setNewProfileName('')
          }}
          okText="保存"
          cancelText="取消"
          confirmLoading={loading}
        >
          <div style={{ marginBottom: 16 }}>
            <Text>将当前配置保存为档案，以后可以一键切换回来。</Text>
          </div>
          <div style={{ marginBottom: 16, padding: '12px', background: 'rgba(255,255,255,0.05)', borderRadius: 8, border: '1px solid #404040' }}>
            <Space direction="vertical" size={4}>
              <Text type="secondary">当前配置：</Text>
              <Space>
                <Tag color={(providerConfig as any)[selectedProvider]?.color}>
                  {(providerConfig as any)[selectedProvider]?.name}
                </Tag>
                <Tag>{form.getFieldValue('model_name') || '未选择'}</Tag>
              </Space>
            </Space>
          </div>
          <Input
            placeholder="请输入档案名称，如: 智谱GLM5、快跑GPT4"
            value={newProfileName}
            onChange={(e) => setNewProfileName(e.target.value)}
            prefix={<SaveOutlined />}
            onPressEnter={handleSaveAsProfile}
            autoFocus
          />
        </Modal>

        {/* B站管理弹窗 */}
        <BilibiliManager
          visible={showBilibiliManager}
          onClose={() => setShowBilibiliManager(false)}
          onUploadSuccess={() => {
            message.success('操作成功')
          }}
        />
      </div>
    </Content>
  )
}

export default SettingsPage
