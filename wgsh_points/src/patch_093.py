# -*- coding: utf-8 -*-
# patch_mini_fluid.py - fluid mini layout + swf scale-to-fit + row menu button
import io

# ---- python page: mini css ----
p = 'mod_wgsh_points.py'
src = io.open(p, encoding='utf-8').read()

old = """.mini .mrow{display:flex;justify-content:space-between;align-items:baseline}
.mini .ml{font-size:10px;color:#8b95a7}
.mini .mname{font-size:12px;color:#dfe6f0;font-weight:bold}
.mini .mval{font-size:16px;font-weight:bold;color:#5ad1ff}
.mini .mval2{font-size:13px;font-weight:bold;color:#9fd894}"""
new = """.mini .mrow{display:flex;justify-content:space-between;align-items:baseline}
.mini .ml{font-size:4.9vw;color:#8b95a7}
.mini .mname{font-size:5.9vw;color:#dfe6f0;font-weight:bold}
.mini .mval{font-size:7.8vw;font-weight:bold;color:#5ad1ff}
.mini .mval2{font-size:6.4vw;font-weight:bold;color:#9fd894}
.mini #root{width:100%;height:100%;display:flex;flex-direction:column;justify-content:center}"""
assert old in src, 'mini css'
src = src.replace(old, new, 1)

old = "body.mini #root{width:193px}"
assert old in src, 'root width'
src = src.replace(old, "", 1)

old = "body.mini{padding:6px;overflow:hidden;border-color:#4a6d92}"
assert old in src, 'mini padding'
src = src.replace(old, "body.mini{padding:1.5vw;overflow:hidden;border-color:#4a6d92}", 1)

old = """function fitMini(){
 var r=document.getElementById('root');
 if(!r)return;
 var k=Math.min(window.innerWidth/205, window.innerHeight/96);
 if(!isFinite(k)||k<=0)k=1;
 r.style.transformOrigin='0 0';
 r.style.transform='scale('+k+')';
 r.style.width='205px';
}
window.addEventListener('resize',function(){if(MODE=='mini')fitMini();});"""
assert old in src, 'fitMini'
src = src.replace(old, "window.addEventListener('resize',function(){if(MODE=='mini')render();});", 1)

old = """ if(MODE=='mini')fitMini();
}
function renderBoard(){"""
assert old in src, 'fitMini call'
src = src.replace(old, """}
function renderBoard(){""", 1)

src = src.replace('# mod_wgsh_points.py v0.9.2', '# mod_wgsh_points.py v0.9.3')
src = src.replace("_log('initialized v0.9.2')", "_log('initialized v0.9.3')")
io.open(p, 'w', encoding='utf-8').write(src)
print('page ok')

# ---- as3: scale-to-fit + row "..." button + RMB ping ----
p = r'../wgsh_points/swf/src/SHPointsPanel.as'
src = io.open(p, encoding='utf-8').read()

old = """      private function centerOnScreen() : void
      {
         var sw:Number = 1920;
         var sh:Number = 1080;
         try
         {
            if(App.appWidth > 0)
            {
               sw = App.appWidth;
               sh = App.appHeight;
            }
         }
         catch(e:Error)
         {
         }
         this._rootBox.x = Math.max(0, Math.floor((sw - 1120) / 2));
         this._rootBox.y = Math.max(0, Math.floor((sh - 640) / 2));
      }"""
assert old in src, 'centerOnScreen'
new = """      private function centerOnScreen() : void
      {
         var sw:Number = 1920;
         var sh:Number = 1080;
         try
         {
            if(App.appWidth > 0)
            {
               sw = App.appWidth;
               sh = App.appHeight;
            }
         }
         catch(e:Error)
         {
         }
         var k:Number = Math.min(1, (sw - 24) / 1120, (sh - 90) / 640);
         if(k < 0.4)
         {
            k = 0.4;
         }
         this._rootBox.scaleX = k;
         this._rootBox.scaleY = k;
         var w:Number = 1120 * k;
         var h:Number = 640 * k;
         this._rootBox.x = Math.max(4, Math.floor((sw - w) / 2));
         this._rootBox.y = Math.max(30, Math.floor((sh - h) / 2) - 20);
      }"""
src = src.replace(old, new, 1)

# row menu button "..." at row end + keep RMB
old = """            rowBtn.buttonMode = true;
            var lineupName:String = l.name;
            rowBtn.addEventListener(MouseEvent.RIGHT_CLICK, function(e:MouseEvent) : void
            {
               rowClick(lineupName, e.localX + 6, e.localY + y - 2);
            });
            this._body.addChild(rowBtn);"""
assert old in src, 'rowBtn'
new = """            rowBtn.buttonMode = true;
            var lineupName:String = l.name;
            rowBtn.addEventListener(MouseEvent.RIGHT_CLICK, function(e:MouseEvent) : void
            {
               if(onDebugPing != null)
               {
                  onDebugPing('rightclick');
               }
               rowClick(lineupName, e.localX + 6, e.localY + y - 2);
            });
            var menuBtn:Sprite = new Sprite();
            menuBtn.graphics.beginFill(0x173247);
            menuBtn.graphics.lineStyle(1, 0x2F6A94);
            menuBtn.graphics.drawRoundRect(0, 0, 34, 16, 4, 4);
            menuBtn.graphics.endFill();
            menuBtn.x = 1062;
            menuBtn.y = y;
            menuBtn.buttonMode = true;
            var dots:TextField = new TextField();
            dots.x = 0;
            dots.y = 1;
            dots.width = 34;
            dots.height = 14;
            dots.selectable = false;
            dots.mouseEnabled = false;
            dots.defaultTextFormat = new TextFormat("_sans", 10, 0xBFE3FF, true);
            dots.htmlText = "<p align='center'>...</p>";
            menuBtn.addChild(dots);
            menuBtn.addEventListener(MouseEvent.CLICK, function(e:MouseEvent) : void
            {
               rowClick(lineupName, menuBtn.x - 130, menuBtn.y - 30);
            });
            this._body.addChild(menuBtn);
            this._body.addChild(rowBtn);"""
src = src.replace(old, new, 1)

# debug ping var
old = """      public var onClosePanel:Function = null;"""
assert old in src, 'vars'
new = """      public var onClosePanel:Function = null;
      public var onDebugPing:Function = null;"""
src = src.replace(old, new, 1)

# python meta handler for ping
io.open(p, 'w', encoding='utf-8').write(src)
print('as3 ok')
