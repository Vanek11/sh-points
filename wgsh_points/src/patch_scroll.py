# -*- coding: utf-8 -*-
# patch_scroll.py - add wheel scrolling + scrollbar to SHPointsPanel
import io

p = r'C:\Users\ПК\Desktop\Project\Ratte\wgsh_points\swf\src\SHPointsPanel.as'
src = io.open(p, encoding='utf-8').read()

old = "   import net.wg.infrastructure.base.AbstractView;"
assert old in src, 'imports'
new = """   import flash.geom.Rectangle;
   import net.wg.infrastructure.base.AbstractView;"""
src = src.replace(old, new, 1)

old = """      private var _body:Sprite = null;
      private var _rootBox:Sprite = null;"""
assert old in src, 'fields'
new = """      private var _body:Sprite = null;
      private var _rootBox:Sprite = null;
      private var _scrollY:Number = 0;
      private var _contentBottom:Number = 0;
      private var _thumb:Sprite = null;"""
src = src.replace(old, new, 1)

old = """         this._body = new Sprite();
         this._body.y = 34;
         this._rootBox.addChild(this._body);"""
assert old in src, 'body create'
new = """         this._body = new Sprite();
         this._body.y = 34;
         this._body.scrollRect = new Rectangle(0, 0, 1120, 606);
         this._rootBox.addChild(this._body);
         this.addEventListener(MouseEvent.MOUSE_WHEEL, this.onWheel);"""
src = src.replace(old, new, 1)

# helpers after onSelfDown (inside class) - anchor on rowClick
old = """      private var _menu:Sprite = null;"""
assert old in src, 'menu anchor'
new = """      private function onWheel(e:MouseEvent) : void
      {
         var maxScroll:Number = Math.max(0, this._contentBottom - 606);
         if(maxScroll <= 0)
         {
            return;
         }
         this._scrollY = Math.max(0, Math.min(maxScroll, this._scrollY - e.delta * 24));
         this.applyScroll();
      }

      private function applyScroll() : void
      {
         if(this._body == null)
         {
            return;
         }
         var r:Rectangle = this._body.scrollRect;
         r.y = this._scrollY;
         this._body.scrollRect = r;
         if(this._thumb != null)
         {
            var maxScroll:Number = Math.max(1, this._contentBottom - 606);
            var th:Number = Math.max(30, 606 * 606 / this._contentBottom);
            var ty:Number = 34 + 606 * this._scrollY / maxScroll;
            this._thumb.y = ty;
            this._thumb.height = th;
            this._thumb.visible = maxScroll > 0;
         }
      }

      private var _menu:Sprite = null;"""
src = src.replace(old, new, 1)

# create thumb in buildUi
old = """         var info:TextField = this.mkText(this._body, 14, 12, 1100, 12, COL_DIM);
         info.htmlText = "Данные загружаются... Клик по составу назначает его «моим составом».";
      }"""
assert old in src, 'info'
new = """         var info:TextField = this.mkText(this._body, 14, 12, 1100, 12, COL_DIM);
         info.htmlText = "Данные загружаются... Клик по составу назначает его «моим составом».";

         var track:Sprite = new Sprite();
         track.graphics.beginFill(0x1C2029);
         track.graphics.drawRoundRect(0, 0, 6, 606, 3, 3);
         track.graphics.endFill();
         track.x = 1110;
         track.y = 34;
         track.mouseEnabled = false;
         this._rootBox.addChild(track);
         this._thumb = new Sprite();
         this._thumb.graphics.beginFill(0x2F6A94);
         this._thumb.graphics.drawRoundRect(0, 0, 6, 120, 3, 3);
         this._thumb.graphics.endFill();
         this._thumb.x = 1110;
         this._thumb.y = 34;
         this._thumb.mouseEnabled = false;
         this._thumb.visible = false;
         this._rootBox.addChild(this._thumb);
      }"""
src = src.replace(old, new, 1)

# track content bottom at end of as_setData
old = """            this.mkText(this._body, 730, y, 180, 12, COL_DIM).htmlText = b.map != null ? b.map : "";
            y += 18;
         }
      }"""
assert old in src, 'data tail'
new = """            this.mkText(this._body, 730, y, 180, 12, COL_DIM).htmlText = b.map != null ? b.map : "";
            y += 18;
         }
         this._contentBottom = y + 10;
         this._scrollY = 0;
         this.applyScroll();
      }"""
src = src.replace(old, new, 1)

# menu position accounts for body offset + scroll
old = """         menu.x = Math.min(sx, 1120 - 270);
         menu.y = Math.min(sy, 640 - 34);"""
assert old in src, 'menu pos'
new = """         menu.x = Math.min(sx, 1120 - 270);
         menu.y = 34 + Math.min(sy, 560) - this._scrollY;"""
src = src.replace(old, new, 1)

io.open(p, 'w', encoding='utf-8').write(src)
print('scroll patch ok')
