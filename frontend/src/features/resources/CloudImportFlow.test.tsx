import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { CloudImport } from './CloudImport'
const slot='burnscape.vendor-cloud.pending.v1'
beforeEach(() => {
  const values=new Map<string,string>()
  vi.stubGlobal('localStorage',{getItem:(k:string)=>values.get(k)??null,setItem:(k:string,v:string)=>values.set(k,v),removeItem:(k:string)=>values.delete(k)})
})
afterEach(()=>{cleanup();vi.unstubAllGlobals()})
function setup(fail=false){
  const calls:{url:string;method:string}[]=[]
  vi.stubGlobal('fetch',vi.fn(async(url:string,init?:RequestInit)=>{
    calls.push({url,method:init?.method??'GET'})
    if(fail && init?.method==='POST')throw Error('disconnected')
    const value=url.endsWith('/options')?{read_enabled:true,import_enabled:true,credential_configured:true}:
      url.includes('/scenes/')?{scene_code:'NEW-SCAN',files:['mesh.obj','mesh.mtl','texture.jpg'],point_count:4}:
      url.includes('/api/model-assets/')?{cloud_files:[{path:'mesh.obj',size_bytes:2048}]}:
      {import_id:'import-'+'a'.repeat(32),scene_code:'NEW-SCAN',outcome:'completed',asset_id:'asset-'+'b'.repeat(32)}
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
it('确认后仅提交一次并展示实际文件',async()=>{
  const calls=setup();await query()
  expect((screen.getByText('确认导入') as HTMLButtonElement).disabled).toBe(true)
  fireEvent.click(screen.getByRole('checkbox'));fireEvent.click(screen.getByText('确认导入'))
  await screen.findByText('2.0 KB')
  expect(calls.filter(x=>x.method==='POST')).toHaveLength(1)
  expect(screen.queryByText('进入该扫描资产空间配置')).toBeNull()
})
it('断线保留原键，不伪造进度，原记录查询不重复提交',async()=>{
  const calls=setup(true);await query()
  fireEvent.click(screen.getByRole('checkbox'));fireEvent.click(screen.getByText('确认导入'))
  await screen.findByText(/连接或本地记录异常/)
  const original=localStorage.getItem(slot)
  expect(screen.getByRole('progressbar').getAttribute('value')).toBeNull()
  fireEvent.click(screen.getByText('查看导入进度'));await screen.findByText('2.0 KB')
  expect(localStorage.getItem(slot)).toBe(original)
  expect(calls.filter(x=>x.method==='POST')).toHaveLength(1)
})
it('只展示五条，默认折叠，不删除后台记录',()=>{
  localStorage.setItem(slot+'.recent',JSON.stringify(Array.from({length:7},(_,i)=>({scene_code:'SCENE-'+i,import_id:'import-'+String(i).repeat(32),outcome:'completed'}))))
  setup();expect(screen.getAllByText('查看结果')).toHaveLength(5)
  expect(screen.queryByText('SCENE-5')).toBeNull()
  expect(screen.getByText('最近导入记录（最多5次）').closest('details')?.open).toBe(false)
})
it('修改场景码撤销确认',async()=>{
  setup();await query();fireEvent.change(screen.getByLabelText('场景码'),{target:{value:'OTHER'}})
  expect(screen.queryByText('确认导入')).toBeNull()
})
