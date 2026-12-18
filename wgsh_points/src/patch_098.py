# -*- coding: utf-8 -*-
# patch_098.py - mini revert to px + swf tab bar + section jump
import io

# ---- 1) python page: mini back to fixed px ----
p = r'C:\Users\ПК\Desktop\Project\Ratte\wgsh_points\src\mod_wgsh_points.py'
src = io.open(p, encoding='utf-8').read()

old = """body.mini{padding:1.5vw;overflow:hidden;border-color:#4a6d92}
body.mini #root{width:100%;height:100%;display:flex;flex-direction:column;justify-content:center}"""
assert old in src, 'mini padding vw'
new = """body.mini{padding:6px;overflow:hidden;border-color:#4a6d92}
body.mini #root{width:193px}"""
src = src.replace(old, new, 1)

old = """.mini .mrow{display:flex;justify-content:space-between;align-items:baseline}
.mini .ml{font-size:4.9vw;color:#8b95a7}
.mini .mname{font-size:5.9vw;color:#dfe6f0;font-weight:bold}
.mini .mval{font-size:7.8vw;font-weight:bold;color:#5ad1ff}
.mini .mval2{font-size:6.4vw;font-weight:bold;color:#9fd894}
.mini #root{width:100%;height:100%;display:flex;flex-direction:column;justify-content:center}"""
assert old in src, 'mini text vw'
new = """.mini .mrow{display:flex;justify-content:space-between;align-items:baseline}
.mini .ml{font-size:10px;color:#8b95a7}
.mini .mname{font-size:12px;color:#dfe6f0;font-weight:bold}
.mini .mval{font-size:16px;font-weight:bold;color:#5ad1ff}
.mini .mval2{font-size:13px;font-weight:bold;color:#9fd894}"""
src = src.replace(old, new, 1)

old = "window.addEventListener('resize',function(){if(MODE=='mini')render();});"
if old in src:
    src = src.replace(old, "", 1)

src = src.replace('# mod_wgsh_points.py v0.9.7', '# mod_wgsh_points.py v0.9.8')
src = src.replace("_log('initialized v0.9.7')", "_log('initialized v0.9.8')")
io.open(p, 'w', encoding='utf-8').write(src)
print('page mini revert ok')

# ---- 2) as3: tabs + section jump + body geometry ----
p = r'C:\Users\ПК\Desktop\Project\Ratte\wgsh_points\swf\src\SHPointsPanel.as'
src = io.open(p, encoding='utf-8').read()

# constants for body geometry
old = """      private var _scrollY:Number = 0;
      private var _contentBottom:Number = 0;"""
assert old in src, 'fields'
new = """      private var _scrollY:Number = 0;
      private var _contentBottom:Number = 0;
      private var _sectionY:Object = {};
      private var _tabs:Sprite = null;

      private static var BODY_Y:int = 58;
      private static var BODY_H:int = 582;"""
src = src.replace(old, new, 1)

# body geometry
old = """         this._body = new Sprite();
         this._body.y = 34;
         this._body.scrollRect = new Rectangle(0, 0, 1120, 606);
         this._rootBox.addChild(this._body);"""
assert old in src, 'body create'
new = """         this._tabs = new Sprite();
         this._tabs.y = 34;
         this._rootBox.addChild(this._tabs);
         this.mkButton(this._tabs, 8, 4, 110, 18, "Составы", function() : void
         {
            gotoSection("lineups");
         });
         this.mkButton(this._tabs, 124, 4, 110, 18, "Игроки", function() : void
         {
            gotoSection("players");
         });
         this.mkButton(this._tabs, 240, 4, 110, 18, "Бои", function() : void
         {
            gotoSection("battles");
         });

         this._body = new Sprite();
         this._body.y = BODY_Y;
         this._body.scrollRect = new Rectangle(0, 0, 1120, BODY_H);
         this._rootBox.addChild(this._body);"""
src = src.replace(old, new, 1)

# track geometry
old = """         track.graphics.drawRoundRect(0, 0, 6, 606, 3, 3);
         track.graphics.endFill();
         track.x = 1110;
         track.y = 34;"""
assert old in src, 'track'
new = """         track.graphics.drawRoundRect(0, 0, 6, BODY_H, 3, 3);
         track.graphics.endFill();
         track.x = 1110;
         track.y = BODY_Y;"""
src = src.replace(old, new, 1)

old = """         this._thumb.y = 34;
         this._thumb.mouseEnabled = false;"""
assert old in src, 'thumb y'
new = """         this._thumb.y = BODY_Y;
         this._thumb.mouseEnabled = false;"""
src = src.replace(old, new, 1)

# wheel
old = """         var maxScroll:Number = Math.max(0, this._contentBottom - 606);
         if(maxScroll <= 0)
         {
            return;
         }"""
assert old in src, 'wheel'
new = """         var maxScroll:Number = Math.max(0, this._contentBottom - BODY_H);
         if(maxScroll <= 0)
         {
            return;
         }"""
src = src.replace(old, new, 1)

# applyScroll
old = """            var maxScroll:Number = Math.max(1, this._contentBottom - 606);
            var th:Number = Math.max(30, Math.min(606, 606 * 606 / this._contentBottom));
            var ty:Number = 34 + (606 - th) * (this._scrollY / maxScroll);"""
assert old in src, 'applyScroll'
new = """            var maxScroll:Number = Math.max(1, this._contentBottom - BODY_H);
            var th:Number = Math.max(30, Math.min(BODY_H, BODY_H * BODY_H / this._contentBottom));
            var ty:Number = BODY_Y + (BODY_H - th) * (this._scrollY / maxScroll);"""
src = src.replace(old, new, 1)

# menu y
old = """         menu.y = 34 + Math.min(sy, 560) - this._scrollY;"""
assert old in src, 'menu y'
new = """         menu.y = BODY_Y + Math.min(sy, BODY_H - 40) - this._scrollY;"""
src = src.replace(old, new, 1)

# renderAll tail + maxScroll
old = """         this._contentBottom = y + 10;
         var maxScroll:Number = Math.max(0, this._contentBottom - 606);"""
assert old in src, 'tail maxscroll'
new = """         this._contentBottom = y + 10;
         var maxScroll:Number = Math.max(0, this._contentBottom - BODY_H);"""
src = src.replace(old, new, 1)

# record section Y positions (in renderAll, before each header render)
old = """         var y:int = 46;

         // ---- lineups ----
         var lineups:Object = data.lineups != null ? data.lineups : [];
         y = this.renderSectionHeader(this._body, y, "Составы (" + lineups.length + ")", "lineups");"""
assert old in src, 'lineups anchor'
new = """         var y:int = 46;

         // ---- lineups ----
         var lineups:Object = data.lineups != null ? data.lineups : [];
         this._sectionY["lineups"] = y;
         y = this.renderSectionHeader(this._body, y, "Составы (" + lineups.length + ")", "lineups");"""
src = src.replace(old, new, 1)

old = """         y = this.renderSectionHeader(this._body, y, "Игроки клана (" + players.length + ")", "players");"""
assert old in src, 'players anchor'
new = """         this._sectionY["players"] = y;
         y = this.renderSectionHeader(this._body, y, "Игроки клана (" + players.length + ")", "players");"""
src = src.replace(old, new, 1)

old = """         y = this.renderSectionHeader(this._body, y, "Последние бои (" + battles.length + ")", "battles");"""
assert old in src, 'battles anchor'
new = """         this._sectionY["battles"] = y;
         y = this.renderSectionHeader(this._body, y, "Последние бои (" + battles.length + ")", "battles");"""
src = src.replace(old, new, 1)

# gotoSection method (before renderSectionHeader)
old = """      private function renderSectionHeader(body:Sprite, y:int, title:String, key:String) : int"""
assert old in src, 'section header anchor'
new = """      private function gotoSection(key:String) : void
      {
         this._open[key] = true;
         if(this._lastData != null)
         {
            this.renderAll(this._lastData);
         }
         var target:Number = this._sectionY[key] != null ? this._sectionY[key] : 0;
         var maxScroll:Number = Math.max(0, this._contentBottom - BODY_H);
         this._scrollY = Math.max(0, Math.min(maxScroll, target - 8));
         this.applyScroll();
      }

      private function renderSectionHeader(body:Sprite, y:int, title:String, key:String) : int"""
src = src.replace(old, new, 1)

io.open(p, 'w', encoding='utf-8').write(src)
print('as3 tabs ok')
