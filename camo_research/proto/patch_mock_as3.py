# -*- coding: utf-8 -*-
"""Патч AS3: макет танка + кнопки режима + маршрутизация списков."""
p = r'camo_editor/swf/src/CamoEditorPanel.as'
s = open(p, encoding='utf-8').read()

# --- Function vars ---
old = """      public var onPickImage:Function = null;
      public var onRequestImageFile:Function = null;"""
new = """      public var onPickImage:Function = null;
      public var onSetMode:Function = null;
      public var onSelectFace:Function = null;
      public var onAssignImage:Function = null;
      public var onRequestImageFile:Function = null;"""
assert old in s, 'vars'
s = s.replace(old, new)

# --- поля макета ---
old = """      private var _lastImagesSig:String = null;"""
new = """      private var _lastImagesSig:String = null;
      private var _mockYaw:Number = 0.7;
      private var _mockHover:String = null;
      private var _mockDownX:Number = 0;
      private var _mockDownYaw:Number = 0;
      private var _mockMoved:Boolean = false;
      private var _mockHoverDirty:Boolean = false;
      private var _mockQuads:Array = [];
      private var _mockWidget:Sprite = null;
      private var _modeWholeBtn:Sprite = null;
      private var _modeFacesBtn:Sprite = null;"""
assert old in s, 'fields'
s = s.replace(old, new)

# --- layout превью: ниже, макет под ним ---
old = """         ph.graphics.drawRect(0, 0, 320, 280);
         ph.graphics.endFill();
         this._previewHolder.addChild(ph);
         this._previewFill = new Sprite();
         this._previewHolder.addChild(this._previewFill);
         var phNote:TextField = this.mkText(this._previewHolder, 8, 130, 304, 11, COL_DIM);"""
new = """         ph.graphics.drawRect(0, 0, 320, 170);
         ph.graphics.endFill();
         this._previewHolder.addChild(ph);
         this._previewFill = new Sprite();
         this._previewHolder.addChild(this._previewFill);
         var phNote:TextField = this.mkText(this._previewHolder, 8, 80, 304, 11, COL_DIM);"""
assert old in s, 'preview box'
s = s.replace(old, new)

old = """         this._busy = this.mkText(this, PREV_X, BODY_Y + 304, PREV_W, 12, 0xFFD700, true);
         this._busy.text = "";

         this.mkText(this, PREV_X, BODY_Y + 330, PREV_W, 12, COL_DIM).text = "Картинки из папки camo_editor\\\\images:";
         this.mkButton(this, PREV_X + PREV_W - 78, BODY_Y + 326, 78, 18, "Обновить", this.callRefresh);
         this._imgContent = new Sprite();
         this._imgContent.x = PREV_X;
         this._imgContent.y = BODY_Y + 348;
         var imgMask:Sprite = new Sprite();
         imgMask.graphics.beginFill(0xFFFFFF);
         imgMask.graphics.drawRect(0, 0, PREV_W, H - BODY_Y - 352);"""
new = """         this._busy = this.mkText(this, PREV_X, BODY_Y + 196, PREV_W, 12, 0xFFD700, true);
         this._busy.text = "";

         // ---- макет танка: тяни мышью для поворота, кликни сторону
         this.mkText(this, PREV_X, BODY_Y + 218, PREV_W, 12, COL_DIM).text = "Макет: тяни мышью для поворота, кликни сторону:";
         this._mockWidget = new Sprite();
         this._mockWidget.x = PREV_X;
         this._mockWidget.y = BODY_Y + 234;
         this._mockWidget.buttonMode = true;
         this.addChild(this._mockWidget);
         var mself:CamoEditorPanel = this;
         this._mockWidget.addEventListener(MouseEvent.MOUSE_DOWN, function(ev:MouseEvent) : void
         {
            mself._mockDragDown = true;
            mself._mockMoved = false;
            mself._mockDownX = mself.mouseX;
            mself._mockDownYaw = mself._mockYaw;
         });
         this._mockWidget.addEventListener(MouseEvent.MOUSE_MOVE, function(ev:MouseEvent) : void
         {
            if(mself._mockDragDown)
            {
               var dx:Number = mself.mouseX - mself._mockDownX;
               if(Math.abs(dx) > 4)
               {
                  mself._mockMoved = true;
               }
               mself._mockYaw = mself._mockDownYaw + dx * 0.012;
               mself.redrawMock();
            }
            else
            {
               mself.updateMockHover();
            }
         });
         this._mockWidget.addEventListener(MouseEvent.MOUSE_OUT, function(ev:MouseEvent) : void
         {
            mself._mockDragDown = false;
            if(mself._mockHover != null)
            {
               mself._mockHover = null;
               mself.redrawMock();
            }
         });
         this._mockWidget.addEventListener(MouseEvent.MOUSE_UP, function(ev:MouseEvent) : void
         {
            if(mself._mockDragDown)
            {
               mself._mockDragDown = false;
               if(!mself._mockMoved && mself._mockHover != null && mself.onSelectFace != null)
               {
                  mself.onSelectFace(mself._mockHover);
               }
            }
         });
         this.redrawMock();

         this.mkText(this, PREV_X, BODY_Y + 386, PREV_W, 12, COL_DIM).text = "Картинки из папки camo_editor\\\\images:";
         this.mkButton(this, PREV_X + PREV_W - 78, BODY_Y + 382, 78, 18, "Обновить", this.callRefresh);
         this._imgContent = new Sprite();
         this._imgContent.x = PREV_X;
         this._imgContent.y = BODY_Y + 404;
         var imgMask:Sprite = new Sprite();
         imgMask.graphics.beginFill(0xFFFFFF);
         imgMask.graphics.drawRect(0, 0, PREV_W, H - 28 - BODY_Y - 404);"""
assert old in s, 'middle column'
s = s.replace(old, new)

old = """         this._imgBottom = Math.max(0, y - (H - BODY_Y - 352) + 10);"""
new = """         this._imgBottom = Math.max(0, y - (H - 28 - BODY_Y - 404) + 10);"""
assert old in s, 'imgBottom'
s = s.replace(old, new)

# --- кнопки режима в шапке превью ---
old = """         this.mkText(this, PREV_X, BODY_Y, PREV_W, 12, COL_DIM).text = "Превью текстуры:";"""
new = """         this.mkText(this, PREV_X, BODY_Y, 110, 12, COL_DIM).text = "Превью:";
         this._modeWholeBtn = this.mkButton(this, PREV_X + 116, BODY_Y - 2, 60, 18, "Целиком", this.makeModeHandler("whole"));
         this._modeFacesBtn = this.mkButton(this, PREV_X + 180, BODY_Y - 2, 88, 18, "По сторонам", this.makeModeHandler("faces"));"""
assert old in s, 'mode btns'
s = s.replace(old, new)

# --- makeModeHandler + макет-функции перед renderPreview ---
old = """      private function renderPreview(b64:Object) : void"""
new = """      private function makeModeHandler(mode:String) : Function
      {
         var self:CamoEditorPanel = this;
         return function() : void
         {
            if(self.onSetMode != null)
            {
               self.onSetMode(mode);
            }
         };
      }

      private function mockProj(cx:Number, cy:Number, x:Number, y:Number, z:Number, cyaw:Number, syaw:Number) : Object
      {
         var rx:Number = x * cyaw - z * syaw;
         var rz:Number = x * syaw + z * cyaw;
         return {"x": cx + rx, "y": cy + y - rz * 0.3, "rz": rz};
      }

      private function mockPushBox(faces:Array, cx:Number, cy:Number, len:Number, hgt:Number, dep:Number, cyaw:Number, syaw:Number, part:String) : void
      {
         var hl:Number = len / 2;
         var hh:Number = hgt / 2;
         var hd:Number = dep / 2;
         var defs:Array = [{"id": part + "_front", "q": [[-hl, -hh, hd], [hl, -hh, hd], [hl, hh, hd], [-hl, hh, hd]]},
            {"id": part + "_rear", "q": [[-hl, -hh, -hd], [hl, -hh, -hd], [hl, hh, -hd], [-hl, hh, -hd]]},
            {"id": part + "_left", "q": [[-hl, -hh, -hd], [-hl, -hh, hd], [-hl, hh, hd], [-hl, hh, -hd]]},
            {"id": part + "_right", "q": [[hl, -hh, -hd], [hl, -hh, hd], [hl, hh, hd], [hl, hh, -hd]]}];
         for(var i:int = 0; i < defs.length; i++)
         {
            var d:Object = defs[i];
            var pts:Array = [];
            var rz:Number = 0;
            for(var k:int = 0; k < 4; k++)
            {
               var p:Object = this.mockProj(cx, cy, d.q[k][0], d.q[k][1], d.q[k][2], cyaw, syaw);
               pts.push(p);
               rz += p.rz;
            }
            faces.push({"id": d.id, "p": pts, "depth": rz / 4});
         }
      }

      private function mockInQuad(px:Number, py:Number, q:Array) : Boolean
      {
         var inside:Boolean = false;
         var n:int = q.length;
         for(var i:int = 0, j:int = n - 1; i < n; j = i++)
         {
            var xi:Number = q[i].x;
            var yi:Number = q[i].y;
            var xj:Number = q[j].x;
            var yj:Number = q[j].y;
            if(((yi > py) != (yj > py)) && (px < (xj - xi) * (py - yi) / (yj - yi + 0.0001) + xi))
            {
               inside = !inside;
            }
         }
         return inside;
      }

      private function redrawMock() : void
      {
         var w:Sprite = this._mockWidget;
         if(w == null)
         {
            return;
         }
         w.graphics.clear();
         w.graphics.beginFill(0x10131A);
         w.graphics.lineStyle(1, 0x24303E);
         w.graphics.drawRoundRect(0, 0, MOCK_W, MOCK_H, 6, 6);
         w.graphics.endFill();
         var cyaw:Number = Math.cos(this._mockYaw);
         var syaw:Number = Math.sin(this._mockYaw);
         var cx:Number = MOCK_W / 2;
         var cy:Number = MOCK_H / 2 + 22;
         var faces:Array = [];
         this.mockPushBox(faces, cx, cy, 170, 44, 64, cyaw, syaw, "hull");
         this.mockPushBox(faces, cx + 12, cy - 40, 100, 34, 52, cyaw, syaw, "turret");
         faces.sort(function(a:Object, b:Object) : Number
         {
            return b.depth - a.depth;
         });
         this._mockQuads = faces;
         var modeFaces:Boolean = this._lastData != null && this._lastData.mode == "faces";
         for(var i:int = 0; i < faces.length; i++)
         {
            var f:Object = faces[i];
            var active:Boolean = modeFaces && this._lastData != null && this._lastData.activeFace == f.id;
            var hover:Boolean = this._mockHover == f.id;
            var hasImg:Boolean = false;
            if(modeFaces && this._lastData != null && this._lastData.faces != null && this._lastData.faces[f.id] != null)
            {
               hasImg = String(this._lastData.faces[f.id].image != null ? this._lastData.faces[f.id].image : "") != "";
            }
            var fill:uint = 0x1A2230;
            if(active)
            {
               fill = 0x2E6E9E;
            }
            else if(hover)
            {
               fill = 0x24506E;
            }
            else if(hasImg)
            {
               fill = 0x1E3A2C;
            }
            w.graphics.beginFill(fill, 0.95);
            w.graphics.lineStyle(1, active || hover ? COL_ACC : 0x3A4A5E);
            w.graphics.moveTo(f.p[0].x, f.p[0].y);
            for(var k:int = 1; k < 4; k++)
            {
               w.graphics.lineTo(f.p[k].x, f.p[k].y);
            }
            w.graphics.lineTo(f.p[0].x, f.p[0].y);
            w.graphics.endFill();
            if(hasImg)
            {
               w.graphics.beginFill(0x9FD894);
               var ccx:Number = (f.p[0].x + f.p[1].x + f.p[2].x + f.p[3].x) / 4;
               var ccy:Number = (f.p[0].y + f.p[1].y + f.p[2].y + f.p[3].y) / 4;
               w.graphics.drawCircle(ccx, ccy, 3);
               w.graphics.endFill();
            }
         }
         if(modeFaces && this._mockHover != null)
         {
            var lbl:TextField = this.mkText(w, 8, 4, MOCK_W - 16, 10, COL_ACC);
            lbl.text = this._mockHover;
         }
      }

      private function updateMockHover() : void
      {
         if(this._mockWidget == null || this._mockDragDown)
         {
            return;
         }
         var mx:Number = this._mockWidget.mouseX;
         var my:Number = this._mockWidget.mouseY;
         if(mx < 0 || my < 0 || mx > MOCK_W || my > MOCK_H)
         {
            if(this._mockHover != null)
            {
               this._mockHover = null;
               this.redrawMock();
            }
            return;
         }
         var near:Array = this._mockQuads.slice().sort(function(a:Object, b:Object) : Number
         {
            return a.depth - b.depth;
         });
         var hit:String = null;
         for(var i:int = 0; i < near.length; i++)
         {
            if(this.mockInQuad(mx, my, near[i].p))
            {
               hit = String(near[i].id);
            }
         }
         if(hit != this._mockHover)
         {
            this._mockHover = hit;
            this.redrawMock();
         }
      }

      private function renderPreview(b64:Object) : void"""
assert old in s, 'mockup funcs'
s = s.replace(old, new)

# --- as_setState: перерисовать макет + подсветка кнопок режима ---
old = """            this._imageName.text = String(state.imageName != null ? state.imageName : "");
            this.setStatus(String(state.status != null ? state.status : ""));
         }
         catch(e:Error)
         {
            this.setStatus("Ошибка отрисовки: " + e.message);
         }"""
new = """            this._imageName.text = String(state.imageName != null ? state.imageName : "");
            this.setStatus(String(state.status != null ? state.status : ""));
            this.updateModeButtons(String(state.mode != null ? state.mode : "whole"));
            this.redrawMock();
         }
         catch(e:Error)
         {
            this.setStatus("Ошибка отрисовки: " + e.message);
         }"""
assert old in s, 'setState'
s = s.replace(old, new)

old = """      private function updateZoneButtons(activeZone:String) : void
      {
         for(var z:String in this._zoneBtns)
         {
            this.setButtonActive(this._zoneBtns[z] as Sprite, z == activeZone);
         }
      }"""
new = """      private function updateZoneButtons(activeZone:String) : void
      {
         for(var z:String in this._zoneBtns)
         {
            this.setButtonActive(this._zoneBtns[z] as Sprite, z == activeZone);
         }
      }

      private function updateModeButtons(mode:String) : void
      {
         if(this._modeWholeBtn != null && this._modeFacesBtn != null)
         {
            this.setButtonActive(this._modeWholeBtn, mode == "whole");
            this.setButtonActive(this._modeFacesBtn, mode == "faces");
         }
      }"""
assert old in s, 'mode btn update'
s = s.replace(old, new)

# --- маршрутизация клика по картинке ---
old = """      private function makeImgRowHandler(name:String) : Function
      {
         var self:CamoEditorPanel = this;
         return function(ev:MouseEvent) : void
         {
            self.pickFromFolder(name);
         };
      }"""
new = """      private function makeImgRowHandler(name:String) : Function
      {
         var self:CamoEditorPanel = this;
         return function(ev:MouseEvent) : void
         {
            var facesMode:Boolean = self._lastData != null && self._lastData.mode == "faces" && self._lastData.activeFace != null;
            if(facesMode && self.onAssignImage != null)
            {
               self.onAssignImage(name);
            }
            else if(self.onRequestImageFile != null)
            {
               self.pickFromFolder(name);
            }
         };
      }"""
assert old in s, 'img row routing'
s = s.replace(old, new)

open(p, 'wb').write(s.encode('utf-8'))
print('AS3 mockup patch: ok')
