'use strict'
// Only trusted entry point. The OS sandbox is mandatory even for the self test.
// Pages share no JS objects. The only value leaving a page context is a JSON string.
const fs = require('node:fs')
const vm = require('node:vm')
const PptxGenJS = require('pptxgenjs')
const job = JSON.parse(fs.readFileSync('job.json', 'utf8'))
const ppt = new PptxGenJS()
ppt.layout = 'LAYOUT_16x9'
ppt.theme = {headFontFace: 'Microsoft YaHei', bodyFontFace: 'Microsoft YaHei', lang: 'zh-CN'}
ppt.author = ''
ppt.company = ''
if (ppt.version !== '4.0.1') throw Error('Requires offline PptxGenJS 4.0.1')
const width = 10, height = 5.625
function pageApi(env) {
  const ops = []
  const resolved = new Set()
  // Keep the five enumerable keys. A registered palette role must never silently become black.
  const theme = new Proxy(Object.freeze(env.theme), {
    get(obj,k) {
      if (typeof k !== 'string' || Reflect.has(obj,k)) return Reflect.get(obj,k)
      if (Object.hasOwn(env.palette,k)) {
        resolved.add(k)
        return env.palette[k]
      }
      throw Error('Unknown theme colour: ' + k + '. Check the registered palette.')
    }
  })
  let count = 0
  const add = (...op) => {
    if (ops.length >= 180) throw Error('Too many objects')
    ops.push(op)
  }
  const slide = {
    set background(value) { add('background', value) },
    addText: (...a) => add('addText', ...a),
    addChart: (...a) => add('addChart', ...a),
    addTable: (...a) => add('addTable', ...a),
    addShape: (...a) => add('addShape', ...a)
  }
  const pres = {
    ShapeType: env.shapeTypes, ChartType: env.chartTypes,
    addSlide() {
      if (++count !== 1) throw Error('Use exactly one addSlide per module')
      return slide
    }
  }
  function visualsFor(s) {
    if (s !== slide) throw Error('Expected the active slide')
    return {
      palette: env.palette,
      backdrop(alias, opts = {}) {
        if (!env.media[alias]) throw Error('Declare a valid image alias in assets and uses')
        if (ops.some(o => o[0] !== 'background')) throw Error('Add the backdrop before foreground objects')
        const asset = env.media[alias]
        const guide = asset.composition
        const tone = !opts.tone || opts.tone === 'auto' ? asset.tone : opts.tone
        const side = !opts.textSide || opts.textSide === 'auto' ? guide.side : opts.textSide
        if (!['left','right','top','bottom'].includes(side) || !['light','dark'].includes(tone))
          throw Error('Invalid textSide or tone')
        const fallback = {left:[.52,.4,4,4.825], right:[5.48,.4,4,4.825],
                          top:[.52,.34,8.96,2], bottom:[.52,3.285,8.96,2]}
        const textZone = opts.textZone ?? (side === guide.side ? guide.zone : fallback[side])
        const [x,y,w,h] = textZone
        add('backdrop', alias, {tone, textSide:side, textZone, focus:opts.focus,
          autoTone:!opts.tone || opts.tone === 'auto',
          autoZone:(!opts.textSide || opts.textSide === 'auto') && !opts.textZone})
        return {...env.ink[tone],side,x,y,w,h}
      },
      image: (alias, opts) => add('image', alias, opts)
    }
  }
  const api = {visualsFor, pageInfo(id) {
    if (id !== env.page.id) throw Error('pageInfo id differs from manifest')
    return {type: env.page.type, index: env.page.index}
  }}
  return {
    load(name) {
      if (name === 'byd-visuals') return api
      throw Error('Only byd-visuals is available')
    },
    run(fn) {
      const module = {exports: {}}
      fn(module, module.exports, this.load)
      const {createSlide, slideConfig} = module.exports
      if (typeof createSlide !== 'function') throw Error('Export synchronous createSlide(pres, theme)')
      if (slideConfig && (slideConfig.type !== env.page.type || slideConfig.index !== env.page.index)) {
        throw Error('Check slideConfig type/index')
      }
      const result = createSlide(pres, theme)
      if (count !== 1 || (result && typeof result.then === 'function')) throw Error('One synchronous slide required')
      return JSON.stringify({ops, resolved:[...resolved]})
    }
  }
}
const effects = [], resolvedRoles = []
function render(page) {
  const src = fs.readFileSync(page.file, 'utf8')
  const env = {page, theme: job.theme, palette: job.palette, ink:job.ink,
    shapeTypes:ppt.ShapeType, chartTypes:ppt.ChartType, media:page.media}
  const code = '(' + pageApi.toString() + ')(' + JSON.stringify(env) +
    ').run(function(module,exports,require){\n"use strict";\n' + src + '\n})'
  const raw = vm.runInNewContext(code, Object.create(null), {
    filename:page.file, timeout:1600, microtaskMode:'afterEvaluate',
    contextCodeGeneration:{strings:false, wasm:false}
  })
  if (typeof raw !== 'string' || raw.length > 500000) throw Error('Invalid page object stream')
  const {ops, resolved} = JSON.parse(raw, (key, value) => {
    if (/^(?:__proto__|prototype|constructor|hyperlink|path|url|media|masterSlideName|autoPage)$/i.test(key)) {
      throw Error('Disallowed option ' + key)
    }
    return value
  })
  if (!Array.isArray(ops) || !ops.length || ops.length > 180) throw Error('Expected 1..180 objects')
  if (!Array.isArray(resolved) || resolved.some(k=>!Object.hasOwn(job.palette,k))) throw Error('Unknown palette role')
  if (resolved.length) resolvedRoles.push({id:page.id,roles:resolved})
  const s = ppt.addSlide()
  s.background = {color:job.theme.bg}
  for (const [order, [key,...args]] of ops.entries()) {
    if (key === 'background') {
      if (!/^[0-9a-f]{6}$/i.test(args[0]?.color)) throw Error('Supply background.color as 6 hex digits')
      s.background = {color:args[0].color}
    } else if (key === 'image' || key === 'backdrop') {
      const [alias, opts] = args
      if (typeof alias !== 'string' || !Object.hasOwn(page.media,alias)) throw Error('Undeclared image')
      const name = 'v5.' + page.id + '.' + order
      let box = {x:0,y:0,w:width,h:height}
      const {file,size} = page.media[alias]
      if (key === 'image') {
        const {x,y,w,h} = opts
        if (![x,y,w,h].every(Number.isFinite) || Math.min(w,h)<=0) throw Error('Image needs x,y,w,h')
        const ratio = Math.min(w/size[0],h/size[1])
        box = {x:x+(w-size[0]*ratio)/2,y:y+(h-size[1]*ratio)/2,w:size[0]*ratio,h:size[1]*ratio}
      }
      s.addImage({path:file,...box,objectName:name+'.photo'})
      if (key === 'backdrop') {
        s.addShape('rect',{...box,objectName:name+'.mask',fill:{color:job.theme.bg},
          line:{transparency:100}, radius:0})
      }
      effects.push({page:page.id,name,alias,kind:key,opts})
    } else if (['addText','addShape','addTable','addChart'].includes(key)) {
      s[key](...args)
    } else throw Error('Unsupported operation')
  }
}
async function main() {
  for (const page of job.pages) {
    try {render(page)} catch (e) {throw Error(page.id+' '+page.file+' '+String(e.message).slice(0,220))}
  }
  fs.writeFileSync('out/effects.json',JSON.stringify({effects,resolvedRoles}))
  await ppt.writeFile({fileName:'out/base.pptx'})
}
main().catch(e=>{console.error(String(e.message).slice(0,400));process.exitCode=1})
