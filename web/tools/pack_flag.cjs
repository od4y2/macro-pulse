// Regenerate the largest flag-icons asset at four times its maximum display
// size. The checked-in result keeps application builds independent of Chrome.
const {chromium}=require('playwright-core')
const {readFileSync,writeFileSync}=require('node:fs')
const {join}=require('node:path')
const assert=require('node:assert/strict')

async function pack(){
  const library=join(__dirname,'../node_modules/flag-icons')
  const icon=readFileSync(join(library,'flags/4x3/mx.svg')).toString('base64')
  const browser=await chromium.launch({channel:'chrome',headless:true,args:['--disable-background-networking']})
  try{
    const page=await browser.newPage({offline:true,serviceWorkers:'block'})
    const encoded=await page.evaluate(async src=>{
      const img=new Image()
      img.width=148
      img.height=111
      img.src='data:image/svg+xml;base64,'+src
      await img.decode()
      const canvas=document.createElement('canvas')
      canvas.width=img.width
      canvas.height=img.height
      const ctx=canvas.getContext('2d')
      ctx.drawImage(img,0,0,img.width,img.height)
      if(ctx.getImageData(4,4,1,1).data[3]!==255)throw new Error('Missing flag')
      return canvas.toDataURL('image/webp',0.96)
    },icon)
    assert.ok(encoded.startsWith('data:image/webp;base64,'))
    const bytes=Buffer.from(encoded.split(',')[1],'base64')
    assert.ok(bytes.length>400&&bytes.length<4000)
    writeFileSync(join(__dirname,'../src/mx.webp'),bytes)
    console.log('flag-icons MX',bytes.length,'bytes')
  }finally{await browser.close()}
}
pack().catch(error=>{console.error(error);process.exitCode=1})
