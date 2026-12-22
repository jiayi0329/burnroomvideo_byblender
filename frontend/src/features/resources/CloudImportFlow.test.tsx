import { afterEach,beforeEach,expect,it,vi } from 'vitest'
import { cleanup,fireEvent,render,screen } from '@testing-library/react'
import { CloudImport } from './CloudImport'
import { pendingSlot,legacySlot,parseJob } from './cloudImportV2'
const id='import-'+'a'.repeat(32)
const done={import_id:id,scene_code:'NEW-SCAN',state:'completed',phase:'persisting',completed_files:1,total_files:1,downloaded_bytes:8,total_download_bytes:null,
 files:[{relative_path:'mesh.obj',size_bytes:2048,sha256:'a'.repeat(64),download_status:'completed',validation_status:'passed',storage_status:'verified'}]}
beforeEach(()=>{
 const values=new Map<string,string>()
 vi.stubGlobal('localStorage',{getItem:(k:string)=>values.get(k)??null,setItem:(k:string,v:string)=>values.set(k,v),removeItem:(k:string)=>values.delete(k)})
})
afterEach(()=>{cleanup();vi.unstubAllGlobals()})
function setup(fail=false,history:unknown[]=[],readFailure=false){
 const calls:{url:string;method:string}[]=[]
 vi.stubGlobal('fetch',vi.fn(async(url:string,init?:RequestInit)=>{
   calls.push({url,method:init?.method??'GET'})
   if(fail&&init?.method==='POST')throw Error('disconnected')
   if(readFailure&&url.includes('/imports/import-'))throw Error('read interrupted')
   const value=url.endsWith('/options')?{schema_version:2,read_enabled:true,import_enabled:true}:
    url==='/local-service/status'?{cloud_import_enabled:true}:
    url.includes('/scenes/')?{scene_code:'NEW-SCAN',files:['mesh.obj','mesh.mtl','texture.jpg'],point_count:4}:
    url.endsWith('/imports')?(init?.method==='POST'?{import_id:id,state:'queued'}:{imports:history}):done
   return new Response(JSON.stringify(value),{headers:{'Content-Type':'application/json'}})
 }))
 render(<CloudImport/>);return calls
}
async function query(){
 fireEvent.change(screen.getByLabelText('场景码'),{target:{value:'NEW-SCAN'}})
 const button=screen.getByText('查询场景') as HTMLButtonElement
 await vi.waitFor(()=>expect(button.disabled).toBe(false))
 fireEvent.click(button);await screen.findByText(/扫描点位 4 个/)
}
it('确认提交202后GET原任务，展示真实校验和存储状态',async()=>{
 const calls=setup();await query()
 expect((screen.getByText('确认导入') as HTMLButtonElement).disabled).toBe(true)
 fireEvent.click(screen.getByRole('checkbox'));fireEvent.click(screen.getByText('确认导入'))
 await screen.findByText('2.0 KB');expect(screen.getByText('已核验')).toBeTruthy()
 expect(calls.filter(x=>x.method==='POST')).toHaveLength(1)
 expect(calls.every(x=>!x.url.startsWith('/api/model-assets'))).toBe(true)
 expect(screen.queryByText('进入该扫描资产空间配置')).toBeNull()
})
it('提交响应丢失按原键摘要只读恢复，不生成假任务ID或重发POST',async()=>{
 const calls=setup(true);await query()
 fireEvent.click(screen.getByRole('checkbox'));fireEvent.click(screen.getByText('确认导入'))
 await screen.findByText('2.0 KB')
 expect(calls.some(x=>/\/submissions\/[a-f0-9]{64}$/.test(x.url))).toBe(true)
 expect(calls.filter(x=>x.method==='POST')).toHaveLength(1)
 expect(JSON.parse(localStorage.getItem(pendingSlot)!).import_id).toBe(id)
})
it('最近五次从后台读取，默认折叠，不使用浏览器历史冒充',async()=>{
 const rows=Array.from({length:7},(_,i)=>({scene_code:'SCENE-'+i,import_id:'import-'+String(i).repeat(32),state:'completed'}))
 const calls=setup(false,rows)
 await screen.findByText('SCENE-0');expect(screen.getAllByText('查看结果')).toHaveLength(5)
 expect(screen.queryByText('SCENE-5')).toBeNull()
 expect(screen.getByText('最近导入记录（最多5次）').closest('details')?.open).toBe(false)
 expect(calls.some(x=>x.url==='/api/vendor-cloud/v2/imports'&&x.method==='GET')).toBe(true)
})
it('修改场景码撤销确认',async()=>{
 setup();await query();fireEvent.change(screen.getByLabelText('场景码'),{target:{value:'OTHER'}})
 expect(screen.queryByText('确认导入')).toBeNull()
})
it('刷新保留原提交，查询失败暂停轮询并允许手动GET',async()=>{
 localStorage.setItem(pendingSlot,JSON.stringify({key:'original-key-123456',scene_code:'NEW-SCAN',import_id:id}))
 const calls=setup(false,[],true)
 await screen.findByText('自动刷新已暂停，不会重新提交下载。')
 expect(calls.filter(x=>x.method==='POST')).toHaveLength(0)
 expect(localStorage.getItem(pendingSlot)).toContain('original-key')
})
it('旧版记录不迁移为v2任务，不清除旧键',async()=>{
 localStorage.setItem(legacySlot,JSON.stringify({import_id:id,key:'original-key'}))
 const calls=setup();await screen.findByText('旧版导入记录尚未核对，新提交暂时锁定。')
 expect((screen.getByText('查询场景') as HTMLButtonElement).disabled).toBe(true)
 expect(calls.some(x=>x.method==='POST')).toBe(false)
 expect(localStorage.getItem(legacySlot)).toBeTruthy()
})
it('非法进度和缺失文件证据拒绝展示成功',()=>{
 expect(()=>parseJob({...done,completed_files:5,total_files:1})).toThrow()
 expect(()=>parseJob({...done,files:[{relative_path:'mesh.obj'}]})).toThrow()
})
it('其他标签页改变原记录时不得清除新提交键',async()=>{
 setup();await query()
 fireEvent.click(screen.getByRole('checkbox'));fireEvent.click(screen.getByText('确认导入'))
 await screen.findByText('2.0 KB')
 const other=JSON.stringify({key:'different-key-123456',scene_code:'OTHER',import_id:'import-'+'b'.repeat(32)})
 localStorage.setItem(pendingSlot,other)
 fireEvent.click(screen.getByText('导入其他场景'))
 await screen.findByText('请求未完成，请查看已有进度，不要重复提交。')
 expect(localStorage.getItem(pendingSlot)).toBe(other)
})
