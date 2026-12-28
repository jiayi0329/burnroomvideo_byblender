import {test,expect} from '@playwright/test'

for(const lostResponse of [false,true]){
 test(`v2导入：${lostResponse?'响应丢失只读恢复':'真实计数轮询与文件状态'}（离线替身）`,async({page})=>{
  const id='import-'+'b'.repeat(32),writes:string[]=[],errors:string[]=[]
  let reads=0
  page.on('pageerror',error=>errors.push(error.message))
  const files=[{relative_path:'mesh.obj',size_bytes:2048,sha256:'a'.repeat(64),download_status:'completed',validation_status:'passed',storage_status:'verified'}]
  const job=(state:string)=>({import_id:id,scene_code:'NEW-SCAN',state,phase:state==='running'?'downloading':'persisting',
    completed_files:state==='completed'?5:2,total_files:5,downloaded_bytes:2048,total_download_bytes:null,
    current_file:state==='running'?'texture1.jpg':null,files:state==='completed'?files:[]})
  await page.route('**/local-service/status',route=>route.fulfill({json:{configured:true,cloud_import_enabled:true}}))
  await page.route('**/api/**',async route=>{
    const request=route.request(),path=new URL(request.url()).pathname
    let value:unknown
    if(request.method()==='POST'){
      writes.push(path);expect(path).toBe('/api/vendor-cloud/v2/imports')
      expect(request.postDataJSON()).toEqual({scene_code:'NEW-SCAN',confirmed:true})
      expect(request.headers()['idempotency-key']).toBeTruthy()
      if(lostResponse){await route.abort();return}
      value={import_id:id,state:'queued'}
    }else if(path==='/api/vendor-cloud/v2/options')value={schema_version:2,read_enabled:true,import_enabled:true}
    else if(path==='/api/vendor-cloud/v2/scenes/NEW-SCAN')value={scene_code:'NEW-SCAN',files:['mesh.obj','mesh.mtl','texture1.jpg'],point_count:4}
    else if(path==='/api/vendor-cloud/v2/imports')value={imports:[{import_id:id,scene_code:'NEW-SCAN',state:'completed',created_at:'2026-12-22T01:00:00Z'}]}
    else if(path.startsWith('/api/vendor-cloud/v2/submissions/')){
      expect(path).toMatch(/submissions\/[a-f0-9]{64}$/)
      value=job('interrupted')
    }else if(path==='/api/vendor-cloud/v2/imports/'+id)value=job(lostResponse?'interrupted':++reads===1?'running':'completed')
    else if(path==='/api/room-jobs/options')value={render_enabled:false}
    else if(path==='/api/room-jobs/sources')value={sources:[]}
    else if(path==='/api/model-assets/options')value={upload_enabled:false,delete_enabled:false}
    else{await route.fulfill({status:404,json:{detail:{code:'offline_route_missing'}}});return}
    await route.fulfill({json:value})
  })
  await page.goto('/scenes')
  const panel=page.getByRole('region',{name:'云端模型导入'})
  await panel.getByLabel('场景码',{exact:true}).fill('NEW-SCAN')
  await panel.getByRole('button',{name:'查询场景',exact:true}).click()
  if(!lostResponse) await panel.screenshot({path:'test-results/scene-query-confirm.png'})
  await expect(panel.getByRole('button',{name:'确认导入',exact:true})).toBeDisabled()
  await panel.getByRole('checkbox').check()
  await panel.getByRole('button',{name:'确认导入',exact:true}).click()
  if(lostResponse){
    await expect(panel.getByRole('heading',{name:'导入中断'})).toBeVisible()
    await page.reload()
    await expect(panel.getByRole('heading',{name:'导入中断'})).toBeVisible()
  }else{
    await expect(panel.getByText('下载文件 · 2／5')).toBeVisible()
    await expect(panel.getByRole('status').filter({hasText:'texture1.jpg'})).toBeVisible()
    await panel.screenshot({path:'test-results/scene-import-progress.png'})
    await expect(panel.getByRole('heading',{name:'导入完成'})).toBeVisible({timeout:12000})
    await expect(panel.getByRole('cell',{name:'已核验',exact:true})).toBeVisible()
    await panel.screenshot({path:'test-results/scene-file-results.png'})
    const before=reads;await page.waitForTimeout(2300);expect(reads).toBe(before)
    await page.reload();await expect(panel.getByRole('heading',{name:'导入完成'})).toBeVisible()
  }
  expect(writes).toEqual(['/api/vendor-cloud/v2/imports'])
  await expect(panel.getByText('最近导入记录（最多5次）').locator('..')).not.toHaveAttribute('open','')
  for(const width of [1440,390]){
    await page.setViewportSize({width,height:1000})
    expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true)
    await panel.screenshot({path:test.info().outputPath(`cloud-v2-${lostResponse?'interrupted':'completed'}-${width}.png`)})
  }
  expect(errors).toEqual([])
 })
}
