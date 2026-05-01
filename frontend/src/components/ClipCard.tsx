import React, { useEffect, useRef, useState } from 'react'
import { Button, Card, Modal, Tooltip, message } from 'antd'
import {
  ClockCircleOutlined,
  DownloadOutlined,
  EditOutlined,
  ExportOutlined,
  PlayCircleOutlined,
  StarFilled,
  UploadOutlined,
} from '@ant-design/icons'
import ReactPlayer from 'react-player'
import { Clip } from '../store/useProjectStore'
import SubtitleEditor from './SubtitleEditor'
import { subtitleEditorApi } from '../services/subtitleEditorApi'
import { SubtitleSegment, VideoEditOperation } from '../types/subtitle'
import BilibiliManager from './BilibiliManager'
import EditableTitle from './EditableTitle'
import { projectApi } from '../services/api'
import './ClipCard.css'

interface ClipCardProps {
  clip: Clip
  videoUrl?: string
  onDownload: (clipId: string) => void
  projectId?: string
  onClipUpdate?: (clipId: string, updates: Partial<Clip>) => void
}

const ClipCard: React.FC<ClipCardProps> = ({
  clip,
  videoUrl,
  onDownload,
  projectId,
  onClipUpdate,
}) => {
  const [showPlayer, setShowPlayer] = useState(false)
  const [videoThumbnail, setVideoThumbnail] = useState<string | null>(null)
  const [showSubtitleEditor, setShowSubtitleEditor] = useState(false)
  const [subtitleData, setSubtitleData] = useState<SubtitleSegment[]>([])
  const [showBilibiliManager, setShowBilibiliManager] = useState(false)
  const playerRef = useRef<ReactPlayer>(null)
  const textRef = useRef<HTMLDivElement>(null)

  const hasEnhancedVideo = Boolean(clip.enhanced_video_path && projectId)
  const playbackUrl = hasEnhancedVideo && projectId
    ? projectApi.getClipVideoUrl(projectId, clip.id, clip.title || clip.generated_title, 'enhanced')
    : videoUrl
  const coverUrl = clip.cover_path && projectId ? projectApi.getClipCoverUrl(projectId, clip.id) : videoThumbnail

  useEffect(() => {
    if (videoUrl) {
      generateThumbnail()
    }
  }, [videoUrl])

  const generateThumbnail = () => {
    if (!videoUrl) return

    const video = document.createElement('video')
    video.crossOrigin = 'anonymous'
    video.currentTime = 1

    video.onloadeddata = () => {
      const canvas = document.createElement('canvas')
      const ctx = canvas.getContext('2d')
      if (!ctx) return

      canvas.width = video.videoWidth
      canvas.height = video.videoHeight
      ctx.drawImage(video, 0, 0)
      setVideoThumbnail(canvas.toDataURL('image/jpeg', 0.8))
    }

    video.src = videoUrl
  }

  const handleCopyPublishCopy = async () => {
    const publish = clip.publish_copy
    const text = [
      publish?.platform_titles?.bilibili || clip.title || clip.generated_title || '',
      publish?.description || clip.recommend_reason || '',
      ...(publish?.tags || []).map((tag) => `#${tag}`),
    ].filter(Boolean).join('\n')

    if (!text) {
      message.info('暂无发布文案')
      return
    }

    await navigator.clipboard.writeText(text)
    message.success('发布文案已复制')
  }

  const handleDownloadWithTitle = async () => {
    try {
      await onDownload(clip.id)
    } catch (error) {
      console.error('下载失败:', error)
      message.error('下载失败')
    }
  }

  const handleExport = async () => {
    if (!projectId) return
    try {
      const result = await projectApi.exportClip(projectId, clip.id)
      if (result.success) {
        message.success(`已导出到: ${result.export_path}`)
      }
    } catch (error: any) {
      const detail = error?.response?.data?.detail || error?.message || '未知错误'
      if (detail.includes('未配置导出路径')) {
        message.warning('请先在设置中配置导出路径')
      } else {
        message.error(`导出失败: ${detail}`)
      }
    }
  }

  const handleOpenSubtitleEditor = async () => {
    message.info('开发中，敬请期待')
  }

  const handleSubtitleEditorClose = () => {
    setShowSubtitleEditor(false)
    setSubtitleData([])
  }

  const handleSubtitleEditorSave = async (operations: VideoEditOperation[]) => {
    if (!projectId) return

    try {
      const deletedSegments = operations
        .filter((op) => op.type === 'delete')
        .flatMap((op) => op.segmentIds)

      if (deletedSegments.length === 0) {
        console.log('没有删除操作')
        return
      }

      const result = await subtitleEditorApi.editClipBySubtitles(projectId, clip.id, deletedSegments)
      if (result.success) {
        console.log('视频编辑成功:', result)
      }
    } catch (error) {
      console.error('视频编辑失败:', error)
    }
  }

  const handleTitleUpdate = (newTitle: string) => {
    onClipUpdate?.(clip.id, { title: newTitle })
  }

  const formatDuration = (seconds: number) => {
    if (!seconds || seconds <= 0) return '00:00'
    const minutes = Math.floor(seconds / 60)
    const remainingSeconds = Math.floor(seconds % 60)
    return `${minutes.toString().padStart(2, '0')}:${remainingSeconds.toString().padStart(2, '0')}`
  }

  const calculateDuration = (startTime: string, endTime: string): number => {
    if (!startTime || !endTime) return 0

    const parseTime = (timeStr: string): number => {
      const normalized = timeStr.replace(',', '.')
      const parts = normalized.split(':')
      if (parts.length !== 3) return 0

      const hours = parseInt(parts[0]) || 0
      const minutes = parseInt(parts[1]) || 0
      const seconds = parseFloat(parts[2]) || 0
      return hours * 3600 + minutes * 60 + seconds
    }

    return Math.max(0, parseTime(endTime) - parseTime(startTime))
  }

  const getDuration = () => {
    if (!clip.start_time || !clip.end_time) return '00:00'
    const start = clip.start_time.replace(',', '.')
    const end = clip.end_time.replace(',', '.')
    return `${start.substring(0, 8)} - ${end.substring(0, 8)}`
  }

  const shortTime = (value?: string) => {
    if (!value) return '--:--'
    return value.replace(',', '.').substring(0, 8)
  }

  const hasReactionFirst = clip.template_type === 'reaction_first'
  const reactionReviewText = hasReactionFirst
    ? `前置: ${clip.hook_text || '高燃反应'} | 回放: ${shortTime(clip.story_start_time)}-${shortTime(clip.story_end_time)}`
    : ''

  const getScoreColor = (score: number) => {
    if (score >= 0.9) return '#52c41a'
    if (score >= 0.8) return '#1890ff'
    if (score >= 0.7) return '#faad14'
    if (score >= 0.6) return '#ff7a45'
    return '#ff4d4f'
  }

  const getDisplayContent = () => {
    if (clip.recommend_reason?.trim()) {
      return clip.recommend_reason
    }

    if (clip.content?.length > 0) {
      const contentPoints = clip.content.filter((item) => {
        const text = item.trim()
        if (text.length > 100) return false
        if (text.split(/[，。！？；："'（）【】]/).length > 3) return false
        return true
      })

      if (contentPoints.length > 0) {
        return contentPoints.join(' ')
      }
    }

    if (clip.outline?.trim()) {
      return clip.outline
    }

    return '暂无内容要点'
  }

  const cardHeight = hasReactionFirst ? 430 : 380
  const bodyHeight = hasReactionFirst ? 230 : 180

  return (
    <>
      <Card
        className="clip-card"
        hoverable
        style={{
          height: `${cardHeight}px`,
          borderRadius: '16px',
          border: '1px solid #303030',
          background: 'linear-gradient(135deg, #1f1f1f 0%, #2a2a2a 100%)',
          overflow: 'hidden',
          cursor: 'pointer',
        }}
        styles={{ body: { padding: 0 } }}
        cover={
          <div
            style={{
              height: '200px',
              background: coverUrl
                ? `url(${coverUrl}) center/cover`
                : 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              position: 'relative',
              cursor: 'pointer',
              overflow: 'hidden',
            }}
            onClick={() => setShowPlayer(true)}
          >
            <div
              className="video-overlay"
              style={{
                position: 'absolute',
                inset: 0,
                background: 'rgba(0,0,0,0.4)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                opacity: 0,
                transition: 'opacity 0.3s ease',
              }}
            >
              <PlayCircleOutlined style={{ fontSize: '40px', color: 'white' }} />
            </div>

            <div
              style={{
                position: 'absolute',
                top: '12px',
                right: '12px',
                background: getScoreColor(clip.final_score),
                color: 'white',
                padding: '4px 8px',
                borderRadius: '8px',
                fontSize: '12px',
                fontWeight: 500,
                display: 'flex',
                alignItems: 'center',
                gap: '4px',
              }}
            >
              <StarFilled style={{ fontSize: '12px' }} />
              {(clip.final_score * 100).toFixed(0)}分
            </div>

            <div
              style={{
                position: 'absolute',
                bottom: '12px',
                left: '12px',
                background: 'rgba(0,0,0,0.7)',
                color: 'white',
                padding: '4px 8px',
                borderRadius: '8px',
                fontSize: '12px',
                fontWeight: 500,
                display: 'flex',
                alignItems: 'center',
                gap: '4px',
              }}
            >
              <ClockCircleOutlined style={{ fontSize: '12px' }} />
              {getDuration()}
            </div>

            <div
              style={{
                position: 'absolute',
                bottom: '12px',
                right: '12px',
                background: 'rgba(0,0,0,0.7)',
                color: 'white',
                padding: '4px 8px',
                borderRadius: '8px',
                fontSize: '12px',
                fontWeight: 500,
              }}
            >
              {formatDuration(calculateDuration(clip.start_time, clip.end_time))}
            </div>
          </div>
        }
      >
        <div
          style={{
            padding: '16px',
            height: `${bodyHeight}px`,
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'space-between',
          }}
        >
          <div style={{ flex: 1, display: 'flex', flexDirection: 'column', minHeight: 0 }}>
            <div style={{ height: '44px', marginBottom: '8px', display: 'flex', alignItems: 'flex-start' }}>
              <EditableTitle
                title={clip.title || clip.generated_title || '未命名片段'}
                clipId={clip.id}
                onTitleUpdate={handleTitleUpdate}
                style={{
                  fontSize: '16px',
                  fontWeight: 600,
                  lineHeight: '1.4',
                  color: '#ffffff',
                  width: '100%',
                }}
              />
            </div>

            <div style={{ height: '58px', marginBottom: '12px', display: 'flex', alignItems: 'flex-start' }}>
              <Tooltip title={getDisplayContent()} placement="top" overlayStyle={{ maxWidth: '300px' }} mouseEnterDelay={0.5}>
                <div
                  ref={textRef}
                  style={{
                    fontSize: '13px',
                    display: '-webkit-box',
                    WebkitLineClamp: 3,
                    WebkitBoxOrient: 'vertical',
                    overflow: 'hidden',
                    lineHeight: '1.5',
                    color: '#b0b0b0',
                    cursor: 'pointer',
                    wordBreak: 'break-word',
                    textOverflow: 'ellipsis',
                    width: '100%',
                  }}
                >
                  {getDisplayContent()}
                </div>
              </Tooltip>
            </div>

            {hasReactionFirst && (
              <Tooltip title={reactionReviewText} placement="top" mouseEnterDelay={0.4}>
                <div
                  style={{
                    height: '42px',
                    marginBottom: '10px',
                    padding: '6px 8px',
                    border: '1px solid rgba(255, 236, 66, 0.28)',
                    borderRadius: '6px',
                    background: 'rgba(255, 236, 66, 0.08)',
                    color: '#ffe95c',
                    fontSize: '12px',
                    lineHeight: '1.35',
                    overflow: 'hidden',
                    display: '-webkit-box',
                    WebkitLineClamp: 2,
                    WebkitBoxOrient: 'vertical',
                    wordBreak: 'break-word',
                  }}
                >
                  反应前置 | {reactionReviewText}
                </div>
              </Tooltip>
            )}
          </div>

          <div style={{ display: 'flex', gap: '8px', height: '28px', alignItems: 'center', marginTop: 'auto' }}>
            <Button
              type="text"
              size="small"
              icon={<PlayCircleOutlined />}
              onClick={() => setShowPlayer(true)}
              style={{
                color: '#4facfe',
                border: '1px solid rgba(79, 172, 254, 0.3)',
                borderRadius: '6px',
                fontSize: '12px',
                height: '28px',
                padding: '0 12px',
                background: 'rgba(79, 172, 254, 0.1)',
              }}
            >
              播放
            </Button>
            <Button
              type="text"
              size="small"
              icon={<DownloadOutlined />}
              onClick={handleDownloadWithTitle}
              style={{
                color: '#52c41a',
                border: '1px solid rgba(82, 196, 26, 0.3)',
                borderRadius: '6px',
                fontSize: '12px',
                height: '28px',
                padding: '0 12px',
                background: 'rgba(82, 196, 26, 0.1)',
              }}
            >
              下载
            </Button>
            <Button
              type="text"
              size="small"
              icon={<UploadOutlined />}
              onClick={handleCopyPublishCopy}
              style={{
                color: '#ff7875',
                border: '1px solid rgba(255, 120, 117, 0.3)',
                borderRadius: '6px',
                fontSize: '12px',
                height: '28px',
                padding: '0 12px',
                background: 'rgba(255, 120, 117, 0.1)',
              }}
            >
              文案
            </Button>
            <Button
              type="text"
              size="small"
              icon={<ExportOutlined />}
              onClick={handleExport}
              style={{
                color: '#36cfc9',
                border: '1px solid rgba(54, 207, 201, 0.3)',
                borderRadius: '6px',
                fontSize: '12px',
                height: '28px',
                padding: '0 12px',
                background: 'rgba(54, 207, 201, 0.1)',
              }}
            >
              导出
            </Button>
          </div>
        </div>
      </Card>

      <Modal
        open={showPlayer}
        onCancel={() => setShowPlayer(false)}
        footer={[
          <Button key="download" type="primary" icon={<DownloadOutlined />} onClick={handleDownloadWithTitle}>
            下载视频
          </Button>,
          <Button key="subtitle" icon={<EditOutlined />} onClick={handleOpenSubtitleEditor}>
            字幕编辑
          </Button>,
          <Button key="copy" icon={<UploadOutlined />} onClick={handleCopyPublishCopy}>
            复制文案
          </Button>,
        ]}
        width={800}
        centered
        destroyOnClose
        styles={{
          header: {
            borderBottom: '1px solid #303030',
            background: '#1f1f1f',
          },
        }}
        closeIcon={<span style={{ color: '#ffffff', fontSize: '16px' }}>x</span>}
        title={
          <div style={{ display: 'flex', alignItems: 'center', width: '100%', paddingRight: '30px' }}>
            <EditableTitle
              title={clip.title || clip.generated_title || '视频预览'}
              clipId={clip.id}
              onTitleUpdate={(newTitle) => {
                console.log('播放器标题已更新:', newTitle)
                onClipUpdate?.(clip.id, { title: newTitle })
              }}
              style={{
                color: '#ffffff',
                fontSize: '16px',
                fontWeight: '500',
                flex: 1,
                maxWidth: 'calc(100% - 40px)',
              }}
            />
          </div>
        }
      >
        {playbackUrl && (
          <ReactPlayer
            ref={playerRef}
            url={playbackUrl}
            width="100%"
            height="400px"
            controls
            playing={showPlayer}
            config={{
              file: {
                attributes: {
                  controlsList: 'nodownload',
                  preload: 'metadata',
                },
                forceHLS: false,
                forceDASH: false,
              },
            }}
            onError={(error) => {
              console.error('ReactPlayer error:', error)
            }}
          />
        )}
      </Modal>

      {showSubtitleEditor && (
        <SubtitleEditor
          videoUrl={videoUrl || ''}
          subtitles={subtitleData}
          onSave={handleSubtitleEditorSave}
          onClose={handleSubtitleEditorClose}
        />
      )}

      <BilibiliManager
        visible={showBilibiliManager}
        onClose={() => setShowBilibiliManager(false)}
        projectId={projectId || ''}
        clipIds={[clip.id]}
        clipTitles={[clip.title || clip.generated_title || '视频片段']}
        onUploadSuccess={() => {
          console.log('B 站操作成功')
        }}
      />
    </>
  )
}

export default ClipCard
