import { Link, useSearchParams } from 'react-router-dom'
import { ArrowRight, Scissors, Ruler, FileBox, Map } from 'lucide-react'
import { PageHeading } from '@/components/PageHeading'
import { Button } from '@/components/ui/button'
import { useResources } from '@/features/resources/context'
import { SpatialPanel } from '@/features/resources/SpatialPanel'
import { RegisteredDownloads } from '@/features/resources/RegisteredDownloads'
import { UploadedRoomProcessing } from '@/features/resources/UploadedRoomProcessing'
export function RoomProcessingPage() {
  const r = useResources()
  const [parameters] = useSearchParams()
  if (parameters.has('asset'))
    return (
      <UploadedRoomProcessing
        key={parameters.get('asset')}
        assetId={parameters.get('asset') ?? ''}
      />
    )
  return (
    <>
      <PageHeading
        number="02"
        title="房间处理工作台"
        description="从全屋扫描提取独立空间，保留几何、材质与核验证据。"
      >
        <Button asChild variant="outline"><Link to="/scenes#model-import"><Scissors size={15} />选择扫描资产进行处理</Link></Button>
      </PageHeading>
      <div className="processing-layout">
        <section className="panel">
          <div className="panel-heading">
            <h2>
              <Map size={17} />
              户型与扫描点位
            </h2>
            <span className="badge">{r.spatialEnabled ? '只读核验' : '待接入'}</span>
          </div>
          <div className="processing-toolbar">
            <label htmlFor="room-select">选择房间</label>
            <select
              id="room-select"
              disabled={!r.sources.length}
              value={r.source ? r.sources.indexOf(r.source) : ''}
              onChange={(e) => r.select(Number(e.target.value))}
            >
              {r.sources.length ? (
                r.sources.map((source, index) => (
                  <option key={index} value={index}>
                    {source.scene_code} / {source.room_id} / 户型 {source.layout_version_id}
                  </option>
                ))
              ) : (
                <option value="">请先连接场景与核验数据</option>
              )}
            </select>
          </div>
          <SpatialPanel />
          <div className="info-note">
            <p>展示已登记的Room8成果；本轮不重新裁切或执行自动高度检测。</p>
          </div>
        </section>
        <div className="processing-aside">
          <section className="panel">
            <div className="panel-heading">
              <h2>
                <Ruler size={17} />
                高度与空间信息
              </h2>
            </div>
            <dl className="data-list">
              <div><dt>空间边界与点位</dt><dd>{r.spatialEnabled ? '由左侧真实空间摘要提供' : '空间摘要尚未启用'}</dd></div>
              <div><dt>自动地板 / 顶面识别</dt><dd>尚未实现</dd></div>
              <div><dt>实测净高 / 置信度</dt><dd>未提供核验结果</dd></div>
              <div><dt>新扫描空间配置</dt><dd><Link to="/scenes#model-import">先选择独立上传的扫描资产</Link></dd></div>
            </dl>
            <p className="panel-note">此页展示历史房间证据。自动高度判定尚未实现，工程屋顶假设不代表实测层高；新资产需独立配置。</p>
          </section>
          <section className="panel">
            <div className="panel-heading">
              <h2>
                <FileBox size={17} />
                独立资产与验证
              </h2>
            </div>
            {['基础 BLEND', '浏览器 GLB', '房间检查图', '技术验证报告'].map((name) => (
              <div className="asset-row" key={name}>
                <span>{name}</span>
                <span className="badge">
                  {r.assets.some(
                    (a) =>
                      a.uploaded &&
                      a.kind ===
                        (
                          {
                            '基础 BLEND': 'room_blend',
                            '浏览器 GLB': 'room_glb',
                            房间检查图: 'room_preview',
                          } as Record<string, string>
                        )[name],
                  )
                    ? '已上传登记'
                    : '接口未提供'}
                </span>
              </div>
            ))}
            <p className="panel-note">资产版本与验证状态由真实登记数据提供。</p>
          </section>
        </div>
      </div>
      <RegisteredDownloads />
      <section className="entry-card">
        <div className="entry-number">下一步</div>
        <div>
          <h3>进入火灾模拟工作台</h3>
          <p>查看已登记且核验过的房间。新上传资产尚未接入此流程，不会自动复用Room8参数。</p>
        </div>
        <Button asChild variant="outline">
          <Link to="/simulation">
            打开模拟工作台 <ArrowRight size={15} />
          </Link>
        </Button>
      </section>
    </>
  )
}
