import { useEffect, useCallback, useState } from 'react'
import { Link } from 'react-router-dom'
import { PageHeading } from '@/components/PageHeading'
import { Button } from '@/components/ui/button'
import { useResources } from './context'
import {
  assetRequest,
  assetUrl,
  modelAsset,
  type ModelAsset,
  AssetRequestError,
} from './modelAssets'
import { SpatialConfiguration } from './SpatialConfiguration'
import { SceneBuild, type BuildCapability } from './SceneBuild'
export function UploadedRoomProcessing({ assetId }: { assetId: string }) {
  const configured = useResources().modelAssetsConfigured
  const [asset, setAsset] = useState<ModelAsset>(),
    [error, setError] = useState('')
  const [capability, setCapability] = useState<{
    spatial_api_available?: boolean
    spatial_context_api_available?: boolean
    scene_build?: BuildCapability
    cpu_obj_processing_enabled?: boolean
  }>({})
  const load = useCallback(async () => {
    setError('')
    setAsset(undefined)
    try {
      assetUrl(assetId)
      const [record, options] = await Promise.all([
        assetRequest(`/api/model-assets/${assetId}`),
        assetRequest<{
          spatial_api_available?: boolean
          spatial_context_api_available?: boolean
          scene_build?: BuildCapability
          cpu_obj_processing_enabled?: boolean
        }>('/api/model-assets/options'),
      ])
      setAsset(modelAsset(record))
      setCapability(options)
    } catch (e) {
      setError(
        e instanceof AssetRequestError
          ? `资产读取失败：${e.code}；追踪 ${e.traceId ?? '未提供'}`
          : '资产编号或记录无效。',
      )
    }
  }, [assetId])
  useEffect(() => {
    let active = true
    queueMicrotask(() => {
      if (active && configured) void load()
    })
    return () => {
      active = false
    }
  }, [configured, load])
  return (
    <div className="uploaded-processing">
      <PageHeading
        number="02"
        title="房间处理工作台"
        description="对当前上传扫描独立配置边界并生成CPU派生资产；不套用Room8。"
      />
      <p className="configuration-summary">
        当前上传资产：<code>{assetId}</code>
      </p>
      <Link to="/scenes">返回场景资源库</Link>
      <Button variant="outline" disabled={!configured} onClick={() => void load()}>
        重新读取当前上传资产
      </Button>
      {error && <p role="alert">{error}</p>}
      {!configured && <p>请先连接资产服务。</p>}
      {asset && (
        <>
          <h2>{asset.filename}</h2>
          <div className="asset-format-grid">
            <div><strong>路线一：完整扫描预览</strong><p>仅生成静态BLEND／GLB，保留整个扫描；不需要边界、屋顶或起火点配置。</p></div>
            <div><strong>路线二：房间裁切与核验</strong><p>按本资产边界保存空间版本，再配置工程高度和低位落点，最后生成独立房间模型。</p></div>
          </div>
          {asset.kind === 'scan_zip' &&
            asset.status === 'awaiting_spatial_configuration' &&
            capability.scene_build?.static_scan_available && (
              <SceneBuild
                assetId={assetId}
                mode="static_scan"
                capability={capability.scene_build}
              />
            )}
          <details className="asset-provenance"><summary>源文件指纹</summary><p>
            源SHA：<code>{asset.sha256}</code>
          </p></details>
          {asset.kind === 'scan_zip' && asset.status === 'awaiting_spatial_configuration' ? (
            capability.spatial_api_available ? (
              <SpatialConfiguration
                key={assetId}
                assetId={assetId}
                processingEnabled={capability.cpu_obj_processing_enabled === true}
                contextAvailable={capability.spatial_context_api_available === true}
                buildCapability={capability.scene_build}
              />
            ) : (
              <p>空间配置接口尚未部署，不能发起CPU处理。</p>
            )
          ) : (
            <p>该资产仅供预览或尚未通过文件校验，不能进入房间处理和渲染。</p>
          )}
        </>
      )}
    </div>
  )
}
