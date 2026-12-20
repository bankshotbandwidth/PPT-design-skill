# 封面、章节与素材

先看图片能不能讲清这一页。封面交代情境，过渡页用章号和短标题带出下一部分，可选留白充足的纸面、光影、风景或同题材细节。保持整套气质，没合适的图就用主题底色。照片只作示意。

1. 用 `ppt media --category cover --query 汽车制造` 或 `ppt media --category chapter --query 交付` 查底图。fallback 只代表备选。也可用 `ppt media --category catalog` 查分组。用 `ppt media --id lib/实际ID` 查看主体和留白。textSide 指文字放哪边，textZone 是推荐文字区 [x,y,w,h]，单位英寸。需要右文就选右侧留白的图，不镜像车标或把大字压在车身上。
2. deck.json 的 assets 登记 `{"scene":"lib/实际ID"}`，页面 uses 写 `["scene"]`。仅支持内置 JPG、PNG。先铺背景，按返回的范围组织整组文字。标题字号和断行由你决定。

```js
const v = visualsFor(s)
const c = v.backdrop('scene')  // 自动选文字侧、焦点、明暗和渐变
const mid = c.y + c.h/2
s.addText('经营复盘', {x:c.x,y:mid-.4,w:c.w,h:.8,
  fontSize:40,bold:true,fontFace:'Microsoft YaHei',color:c.ink,margin:0})
```

c.side 为 left、right、top 或 bottom，c.x/y/w/h 是可用区域，c.ink、c.accent、c.bg 是文字、强调、衬底色。标题、日期和副题靠拢成组，别把三行拉满全高。上下留白区较矮，章号与标题可以同行。放不下时先精简或分行，再考虑换图。用 `c.w*72` 估算一行中文可用磅数。

有明确要求时可传第二个参数 `{tone:'dark'}` 或自定 textSide、textZone、focus（原图相对焦点）。tone 可选 auto、light、dark。显式指定位置会保留，文字不会自动搬动。若回执提示文字框或渐变进入主体，检查实际文字框，优先改回自动并使用返回坐标，必要时换图。避免硬边色块和重复蒙版。

透明主体或普通配图用 `v.image('part',{x:5.6,y:1.2,w:3.8,h:3.5})` 保持比例。数字页不需要图时 uses 留空数组。
