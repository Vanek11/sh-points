# -*- coding: utf-8 -*-
# patch_096.py - menu backdrop, pager fixes, scroll keep, thumb clamp, spacing
import io

p = r'C:\Users\ПК\Desktop\Project\Ratte\wgsh_points\swf\src\SHPointsPanel.as'
src = io.open(p, encoding='utf-8').read()

# 1) mkButton label escape (< >)
old = """         var t:TextField = this.mkText(b, 0, Math.floor((h - 16) / 2), w, 12, 0xBFE3FF);
         t.htmlText = "<p align=\\'center\\'>" + label + "</p>";"""
assert old in src, 'mkButton label'
new = """         var t:TextField = this.mkText(b, 0, Math.floor((h - 16) / 2), w, 12, 0xBFE3FF);
         var safeLabel:String = label;
         if(safeLabel == "<")
         {
            safeLabel = "&lt;";
         }
         else if(safeLabel == ">")
         {
            safeLabel = "&gt;";
         }
         t.htmlText = "<p align=\\'center\\'>" + safeLabel + "</p>";"""
src = src.replace(old, new, 1)

# 2) spacing: head at 6, sections start at 44
old = """         var head:TextField = this.mkText(this._body, 14, 8, 1100, 13, COL_DIM);"""
assert old in src, 'head'
new = """         var head:TextField = this.mkText(this._body, 14, 6, 1100, 13, COL_DIM);"""
src = src.replace(old, new, 1)
src = src.replace("""            "  ·  личные: " + this.fmt(data.my_fame);
         var y:int = 34;""", """            "  ·  личные: " + this.fmt(data.my_fame);
         var y:int = 46;""", 1)

# 3) keep scroll across re-renders (reset only on fresh data via as_setData)
old = """      public function as_setData(data:Object) : void
      {
         this._lastData = data;
         this.renderAll(data);
      }"""
assert old in src, 'as_setData'
new = """      public function as_setData(data:Object) : void
      {
         this._lastData = data;
         this._keepScroll = false;
         this.renderAll(data);
      }

      private var _keepScroll:Boolean = false;"""
src = src.replace(old, new, 1)

old = """         while(this._body.numChildren > 0)
         {
            this._body.removeChildAt(0);
         }
         this.hideMenu();
         this._scrollY = 0;"""
assert old in src, 'renderAll head'
new = """         var savedY:Number = this._scrollY;
         var hadContent:Boolean = this._contentBottom > 0;
         while(this._body.numChildren > 0)
         {
            this._body.removeChildAt(0);
         }
         this.hideMenu();
         this._scrollY = this._keepScroll && hadContent ? savedY : 0;"""
src = src.replace(old, new, 1)

old = """         this._contentBottom = y + 10;
         this._scrollY = 0;
         this.applyScroll();
      }"""
assert old in src, 'renderAll tail'
new = """         this._contentBottom = y + 10;
         var maxScroll:Number = Math.max(0, this._contentBottom - 606);
         this._scrollY = Math.min(this._scrollY, maxScroll);
         this._keepScroll = true;
         this.applyScroll();
      }"""
src = src.replace(old, new, 1)

# 4) thumb clamp within track
old = """         if(this._thumb != null)
         {
            var maxScroll:Number = Math.max(1, this._contentBottom - 606);
            var th:Number = Math.max(30, 606 * 606 / this._contentBottom);
            var ty:Number = 34 + 606 * this._scrollY / maxScroll;
            this._thumb.y = ty;
            this._thumb.height = th;
            this._thumb.visible = maxScroll > 0;
         }"""
assert old in src, 'thumb'
new = """         if(this._thumb != null)
         {
            var maxScroll:Number = Math.max(1, this._contentBottom - 606);
            var th:Number = Math.max(30, Math.min(606, 606 * 606 / this._contentBottom));
            var ty:Number = 34 + (606 - th) * (this._scrollY / maxScroll);
            this._thumb.y = ty;
            this._thumb.height = th;
            this._thumb.visible = maxScroll > 0;
         }"""
src = src.replace(old, new, 1)

# 5) menu: backdrop instead of stage listener
old = """      private function rowClick(name:String, sx:Number, sy:Number) : void
      {
         this.hideMenu();
         var menu:Sprite = new Sprite();"""
assert old in src, 'rowClick head'
new = """      private var _backdrop:Sprite = null;

      private function rowClick(name:String, sx:Number, sy:Number) : void
      {
         this.hideMenu();
         var backdrop:Sprite = new Sprite();
         backdrop.graphics.beginFill(0, 0.01);
         backdrop.graphics.drawRect(0, 0, 3000, 2000);
         backdrop.graphics.endFill();
         backdrop.addEventListener(MouseEvent.MOUSE_DOWN, function(e:MouseEvent) : void
         {
            hideMenu();
         });
         this._backdrop = backdrop;
         this._rootBox.addChild(backdrop);
         var menu:Sprite = new Sprite();"""
src = src.replace(old, new, 1)

old = """         this._menu = menu;
         this._rootBox.addChild(menu);
         stage.addEventListener(MouseEvent.MOUSE_DOWN, this.onMenuStageDown);
      }

      private function onMenuStageDown(e:MouseEvent) : void
      {
         this.hideMenu();
         if(stage != null)
         {
            stage.removeEventListener(MouseEvent.MOUSE_DOWN, this.onMenuStageDown);
         }
      }"""
assert old in src, 'menu stage'
new = """         this._menu = menu;
         this._rootBox.addChild(menu);
      }"""
src = src.replace(old, new, 1)

old = """      private function hideMenu() : void
      {
         if(this._menu != null)
         {
            if(this._menu.parent)
            {
               this._menu.parent.removeChild(this._menu);
            }
            this._menu = null;
         }
      }"""
assert old in src, 'hideMenu'
new = """      private function hideMenu() : void
      {
         if(this._menu != null)
         {
            if(this._menu.parent)
            {
               this._menu.parent.removeChild(this._menu);
            }
            this._menu = null;
         }
         if(this._backdrop != null)
         {
            if(this._backdrop.parent)
            {
               this._backdrop.parent.removeChild(this._backdrop);
            }
            this._backdrop = null;
         }
      }"""
src = src.replace(old, new, 1)

# 6) battles size buttons 5/10/25
old = """               this.mkButton(this._body, 210, by + 4, 140, 12, COL_DIM).htmlText = "по " + this._battlePageSize + " боёв";"""
# actual line differs; find real one
import re
m = re.search(r'this\.mkText\(this\._body, 210, by \+ 4, 140, 12, COL_DIM\)\.htmlText = "по " \+ this\._battlePageSize \+ " боёв";', src)
assert m, 'battles size text'
src = src.replace(m.group(0), '// size buttons below', 1)

old = """               this.mkText(this._body, 210, by + 4, 140, 12, COL_DIM).htmlText = "по " + this._battlePageSize + " боёв";
            }
            y = by + 28;"""
assert old in src, 'battles pager tail'
new = """               var bSizes:Array = [5, 10, 25];
               for(var bsi:int = 0; bsi < bSizes.length; bsi++)
               {
                  var bsz:int = bSizes[bsi];
                  var bszActive:Boolean = this._battlePageSize == bsz;
                  this.mkButton(this._body, 240 + bsi * 40, by, 34, 20, "" + bsz, this.makeBattleSizeHandler(bsz), bszActive);
               }
            }
            y = by + 28;"""
src = src.replace(old, new, 1)

old = """      private function makePlayerSizeHandler(sz:int) : Function"""
assert old in src, 'size handler anchor'
new = """      private function makeBattleSizeHandler(sz:int) : Function
      {
         var self:SHPointsPanel = this;
         return function() : void
         {
            self._battlePageSize = sz;
            self._battlePage = 0;
            if(self._lastData != null)
            {
               self.renderAll(self._lastData);
            }
         };
      }

      private function makePlayerSizeHandler(sz:int) : Function"""
src = src.replace(old, new, 1)

io.open(p, 'w', encoding='utf-8').write(src)
print('patch 096 ok')
