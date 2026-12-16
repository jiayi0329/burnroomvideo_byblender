import { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, useLocation } from 'react-router-dom'
import { Context, empty } from '@/features/resources/context'
import { ModelAssetLibrary } from '@/features/resources/ModelAssetLibrary'
import { UploadedRoomProcessing } from '@/features/resources/UploadedRoomProcessing'
import { assetRequest } from '@/features/resources/modelAssets'
import '@/index.css'

export function Flow() {
  const [connected, setConnected] = useState(false)
  const location = useLocation()
  const asset = new URLSearchParams(location.search).get('asset')
  useEffect(() => {
    let live = true
    void assetRequest('/api/model-assets/options')
      .then(() => {
        if (live) setConnected(true)
      })
      .catch(() => {
        if (live) setConnected(false)
      })
    return () => {
      live = false
    }
  }, [])
  return (
    <main style={{ maxWidth: 1200, margin: '0 auto', padding: 24 }}>
      <h1>既有真实扫描资产 · 本地只读联调</h1>
      <p>使用已下载的真实登记与构建产物，未连接生产服务。写请求被拒绝，不启动构建或渲染。</p>
      {!connected && <p role="alert">本地只读资产服务尚未连接。</p>}
      <Context.Provider value={{ ...empty, modelAssetsConfigured: connected }}>
        {asset ? <UploadedRoomProcessing key={asset} assetId={asset} /> : <ModelAssetLibrary />}
      </Context.Provider>
    </main>
  )
}
createRoot(document.getElementById('root')!).render(
  <BrowserRouter>
    <Flow />
  </BrowserRouter>,
)
