import {useState} from 'react'
import {Button} from '@/components/ui/button'
import {assetRequest,AssetRequestError} from './modelAssets'
export function SpatialConfiguration({assetId}:{assetId:string}){
  const [text,setText]=useState(''),[confirmed,setConfirmed]=useState(false),[busy,setBusy]=useState(false),[message,setMessage]=useState('')
  async function check(){
    setBusy(true);setMessage('')
    try{
      const polygon=JSON.parse(text)
      const result=await assetRequest<{triangle_count:number;retained_source_face_count:number}>(`/api/model-assets/${assetId}/spatial-preview`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({polygon,coordinate_basis:'raw_obj_xy',units:'metres',confirmed})})
      setMessage(`CPU裁切预检完成：保留原面 ${result.retained_source_face_count}，输出三角形 ${result.triangle_count}。尚未保存空间配置或生成房间资产，不代表空间审核通过。`)
    }catch(e){setMessage(e instanceof AssetRequestError?`空间预检失败：${e.code}；追踪 ${e.traceId??'未提供'}`:'边界必须是有效的JSON二维坐标数组，请检查后重试。')}
    finally{setBusy(false)}
  }
  return <section className="panel"><div className="panel-heading"><h3>新扫描资产空间配置预检</h3></div><div className="parameter-body">
    <p>请填写该模型自己的原始OBJ XY边界。没有默认坐标、默认层高或默认起火点。</p>
    <label className="field">房间边界JSON<textarea aria-label="新资产边界JSON" value={text} disabled={busy} onChange={e=>{setText(e.target.value);setConfirmed(false);setMessage('')}}/></label>
    <label className="confirmation"><input type="checkbox" checked={confirmed} disabled={busy} onChange={e=>setConfirmed(e.target.checked)}/>我已核对该模型以米为单位，使用原始OBJ XY平面，不套用Room8数据</label>
    <Button variant="outline" disabled={busy||!confirmed||!text} onClick={()=>void check()}>校验边界并预检裁切（CPU）</Button>
    {message&&<p role="status">{message}</p>}
  </div></section>
}
