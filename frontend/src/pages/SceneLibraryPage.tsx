import { PageHeading } from '@/components/PageHeading'
import { useResources } from '@/features/resources/context'
import { CloudImport } from '@/features/resources/CloudImport'
export function SceneLibraryPage() {
  const r = useResources()
  return <div className="scene-import-page">
    <PageHeading number="01" title="导入云端模型" description="输入场景码，将模型导入系统，无需先下载到本地。" />
    <CloudImport configured={r.modelAssetsConfigured === true} />
  </div>
}
