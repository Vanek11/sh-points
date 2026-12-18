# -*- coding: utf-8 -*-
# patch_0100.py - 0.10.0: yellow drawn star, spacing, freshness, sorting, mini scale
import io

# ================= AS3 =================
p = r'C:\Users\ПК\Desktop\Project\Ratte\wgsh_points\swf\src\SHPointsPanel.as'
src = io.open(p, encoding='utf-8').read()

# imports + fields
old = """   import flash.geom.Rectangle;
   import flash.text.TextField;
   import flash.text.TextFormat;"""
assert old in src, 'imports'
new = """   import flash.geom.Rectangle;
   import flash.text.TextField;
   import flash.text.TextFormat;
   import flash.utils.Timer;
   import flash.events.TimerEvent;"""
src = src.replace(old, new, 1)

old = """      private var _sectionY:Object = {};
      private var _tabs:Sprite = null;"""
assert old in src, 'fields2'
new = """      private var _sectionY:Object = {};
      private var _tabs:Sprite = null;
      private var _fresh:TextField = null;
      private var _timer:Timer = null;
      private var _sortKey:String = "fame";
      private var _sortDir:int = -1;"""
src = src.replace(old, new, 1)

# geometry: info gap
old = """      private static var BODY_Y:int = 84;
      private static var BODY_H:int = 556;"""
assert old in src, 'geo'
new = """      private static var BODY_Y:int = 96;
      private static var BODY_H:int = 544;"""
src = src.replace(old, new, 1)

# freshness field in header + timer
old = """         this.mkButton(this._header, 940, 5, 118, 24, "Обновить", this.doRefresh);
         this.mkButton(this._header, 1064, 5, 34, 24, "X", this.doClose);"""
assert old in src, 'header buttons'
new = """         this._fresh = this.mkText(this._header, 620, 10, 300, 12, COL_DIM);
         this._fresh.htmlText = "<p align=\'right\'>обновлено: -</p>";
         this._timer = new Timer(1000);
         this._timer.addEventListener(TimerEvent.TIMER, this.onTimer);
         this._timer.start();

         this.mkButton(this._header, 940, 5, 118, 24, "Обновить", this.doRefresh);
         this.mkButton(this._header, 1064, 5, 34, 24, "X", this.doClose);"""
src = src.replace(old, new, 1)

# timer handler + star drawing (add before hideMenu)
old = """      private function hideMenu() : void"""
assert old in src, 'hideMenu anchor'
new = """      private function onTimer(e:TimerEvent) : void
      {
         if(this._fresh == null)
         {
            return;
         }
         if(_DATA == null || _DATA.generated_at == null || _DATA.status == "loading")
         {
            this._fresh.htmlText = "<p align=\'right\'>обновление...</p>";
            return;
         }
         var age:int = int(getTimer() / 1000) - int(_DATA.generated_at);
         var txt:String = "обновлено " + age + " сек назад";
         if(age > 600)
         {
            txt += " ( устарело )";
         }
         this._fresh.htmlText = "<p align=\'right\'>" + txt + "</p>";
      }

      private function drawStar(parent:Sprite, cx:Number, cy:Number, r:Number, color:uint) : void
      {
         var s:Sprite = new Sprite();
         s.graphics.beginFill(color);
         var i:int = 0;
         for(i = 0; i < 10; i++)
         {
            var ang:Number = -Math.PI / 2 + i * Math.PI / 5;
            var rr:Number = i % 2 == 0 ? r : r * 0.45;
            var px:Number = cx + rr * Math.cos(ang);
            var py:Number = cy + rr * Math.sin(ang);
            if(i == 0)
            {
               s.graphics.moveTo(px, py);
            }
            else
            {
               s.graphics.lineTo(px, py);
            }
         }
         s.graphics.endFill();
         parent.addChild(s);
      }

      private function hideMenu() : void"""
src = src.replace(old, new, 1)

# freshness needs generated_at as unix seconds relative to getTimer? getTimer is uptime, not epoch.
# simpler: use flash Date.now equivalent: (new Date()).time / 1000 - generated_at works if generated_at is epoch.
old = """         var age:int = int(getTimer() / 1000) - int(_DATA.generated_at);"""
assert old in src, 'age calc'
new = """         var age:int = int((new Date()).time / 1000) - int(_DATA.generated_at);"""
src = src.replace(old, new, 1)

# sortable lineups header + sorted rows + drawn star
old = """         if(this._open.lineups)
         {
            var cols:Array = [
               {x:14, w:250, t:"Командир"},
               {x:270, w:70, t:"Боёв"},
               {x:350, w:70, t:"%"},
               {x:430, w:120, t:"Очки"},
               {x:560, w:90, t:"Ср/бой"},
               {x:660, w:90, t:"Доля"},
               {x:760, w:110, t:"Посл. прайм"}];
            for(var ci:int = 0; ci < cols.length; ci++)
            {
               this.mkText(this._body, cols[ci].x, y, cols[ci].w, 11, COL_DIM).htmlText = cols[ci].t;
            }
            y += 16;
            for(var i:int = 0; i < lineups.length; i++)
            {
               var l:Object = lineups[i];
               var isMe:Boolean = l.name == data.my_commander;
               if(isMe)
               {
                  var hl:Sprite = new Sprite();
                  hl.graphics.beginFill(COL_HL);
                  hl.graphics.drawRect(6, y - 2, 1108, 20);
                  hl.graphics.endFill();
                  this._body.addChild(hl);
               }
               this.mkText(this._body, cols[0].x, y, cols[0].w, 12, COL_TEXT, isMe).htmlText =
                  (isMe ? "* " : "") + l.name;"""
assert old in src, 'lineups block'
new = """         if(this._open.lineups)
         {
            var cols:Array = [
               {x:14, w:250, t:"Командир", k:"name"},
               {x:270, w:70, t:"Боёв", k:"battles"},
               {x:350, w:70, t:"%", k:"winrate"},
               {x:430, w:120, t:"Очки", k:"fame"},
               {x:560, w:90, t:"Ср/бой", k:"avg"},
               {x:660, w:90, t:"Доля", k:"share"},
               {x:760, w:110, t:"Посл. прайм", k:"last"}];
            for(var ci:int = 0; ci < cols.length; ci++)
            {
               var c:Object = cols[ci];
               if(c.k == "name")
               {
                  this.mkText(this._body, c.x, y, c.w, 11, COL_DIM).htmlText = c.t;
               }
               else
               {
                  var arrowTxt:String = "";
                  if(this._sortKey == c.k)
                  {
                     arrowTxt = this._sortDir < 0 ? " v" : " ^";
                  }
                  var hBtn:Sprite = new Sprite();
                  hBtn.graphics.beginFill(0, 0);
                  hBtn.graphics.drawRect(0, 0, c.w, 16);
                  hBtn.graphics.endFill();
                  hBtn.x = c.x;
                  hBtn.y = y - 2;
                  hBtn.buttonMode = true;
                  var ht:TextField = this.mkText(hBtn, 0, 2, c.w, 11, this._sortKey == c.k ? COL_ACC : COL_DIM);
                  ht.htmlText = c.t + arrowTxt;
                  var sortK:String = c.k;
                  hBtn.addEventListener(MouseEvent.CLICK, function(e:MouseEvent) : void
                  {
                     if(_sortKey == sortK)
                     {
                        _sortDir = -_sortDir;
                     }
                     else
                     {
                        _sortKey = sortK;
                        _sortDir = -1;
                     }
                     if(_lastData != null)
                     {
                        _keepScroll = true;
                        renderAll(_lastData);
                     }
                  });
                  this._body.addChild(hBtn);
               }
            }
            y += 16;
            var sorted:Object = [];
            for(var li:int = 0; li < lineups.length; li++)
            {
               sorted.push(lineups[li]);
            }
            var self:SHPointsPanel = this;
            sorted.sort(function(a:Object, b:Object) : int
            {
               var av:Number = 0;
               var bv:Number = 0;
               if(_sortKey == "name")
               {
                  return String(a.name).localeCompare(String(b.name)) * self._sortDir;
               }
               if(_sortKey == "winrate" || _sortKey == "share")
               {
                  av = parseFloat(a[_sortKey]);
                  bv = parseFloat(b[_sortKey]);
               }
               else
               {
                  av = Number(a[_sortKey]);
                  bv = Number(b[_sortKey]);
               }
               if(isNaN(av))
               {
                  av = -1e9;
               }
               if(isNaN(bv))
               {
                  bv = -1e9;
               }
               return (av - bv) * self._sortDir;
            });
            for(var i:int = 0; i < sorted.length; i++)
            {
               var l:Object = sorted[i];
               var isMe:Boolean = l.name == data.my_commander;
               if(isMe)
               {
                  var hl:Sprite = new Sprite();
                  hl.graphics.beginFill(COL_HL);
                  hl.graphics.drawRect(6, y - 2, 1108, 20);
                  hl.graphics.endFill();
                  this._body.addChild(hl);
                  this.drawStar(this._body, cols[0].x + 7, y + 8, 8, 0xFFD700);
               }
               this.mkText(this._body, cols[0].x + (isMe ? 18 : 0), y, cols[0].w - (isMe ? 18 : 0), 12, COL_TEXT, isMe).htmlText = l.name;"""
src = src.replace(old, new, 1)

io.open(p, 'w', encoding='utf-8').write(src)
print('as3 0100 ok')

# ================= python: mini transform-scale =================
p = r'C:\Users\ПК\Desktop\Project\Ratte\wgsh_points\src\mod_wgsh_points.py'
src = io.open(p, encoding='utf-8').read()

old = """body.mini{padding:6px;overflow:hidden;border-color:#4a6d92}
body.mini #root{width:193px}"""
assert old in src, 'mini css'
new = """body.mini{padding:0;overflow:hidden;border-color:#4a6d92}
body.mini #root{width:193px;transform-origin:0 0}"""
src = src.replace(old, new, 1)

old = """ h+='</div>';
 el.innerHTML=h;
}
function renderBoard(){"""
assert old in src, 'renderMini tail'
new = """ h+='</div>';
 el.innerHTML=h;
 var k=window.innerWidth/193;
 if(isFinite(k)&&k>0){el.style.transform='scale('+k+')';}
}
function renderBoard(){"""
src = src.replace(old, new, 1)

old = "window.addEventListener('resize',function(){if(MODE=='mini')render();});"
assert old in src, 'resize listener'
new = "window.addEventListener('resize',function(){if(MODE=='mini')render();});\nwindow.addEventListener('load',function(){if(MODE=='mini')render();});"
src = src.replace(old, new, 1)

src = src.replace('# mod_wgsh_points.py v0.9.9', '# mod_wgsh_points.py v0.10.0')
src = src.replace("_log('initialized v0.9.9')", "_log('initialized v0.10.0')")
io.open(p, 'w', encoding='utf-8').write(src)
print('mini scale ok')
