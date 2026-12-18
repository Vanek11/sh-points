package
{
   import flash.display.Sprite;
   import flash.display.DisplayObject;
   import flash.display.StageAlign;
   import flash.display.StageScaleMode;
   import flash.events.Event;
   import flash.events.MouseEvent;
   import flash.geom.Rectangle;
   import flash.text.TextField;
   import flash.text.TextFormat;
   import App;
   import net.wg.infrastructure.base.AbstractView;

   public class SHUnfreezePanel extends AbstractView
   {
      public var onRefresh:Function = null;
      public var onUnfreezeOne:Function = null;
      public var onUnfreezeAll:Function = null;
      public var onClosePanel:Function = null;
      public var onDebugPing:Function = null;

      private var _rootBox:Sprite = null;
      private var _body:Sprite = null;
      private var _status:TextField = null;
      private var _priceTf:TextField = null;
      private var _lastData:Object = null;
      private var _open:Object = null;          // spa_id -> true (раскрытые бойцы)
      private var _pending:Object = null;       // ключ "spa_id:cd|all" -> true (запрос в полёте)
      private var _scrollY:Number = 0;
      private var _contentBottom:Number = 0;
      private var _dragging:Boolean = false;
      private var _dragOffX:Number = 0;
      private var _dragOffY:Number = 0;
      private var _pingPending:String = null;   // пинг до привязки DAAPI - отдадим при первом as_setData

      private static var PANEL_W:int = 620;
      private static var HEADER_H:int = 56;
      private static var BODY_Y:int = HEADER_H;
      private static var BODY_H:int = 430;
      private static var FOOTER_H:int = 42;
      private static var ROW_H:int = 34;

      private static var COL_BG:uint = 0x14161C;
      private static var COL_PANEL:uint = 0x1B1F2A;
      private static var COL_ROW:uint = 0x202734;
      private static var COL_ROW_HL:uint = 0x2A3444;
      private static var COL_TEXT:uint = 0xDFE6F0;
      private static var COL_DIM:uint = 0x8B95A7;
      private static var COL_ACC:uint = 0x5AD1FF;
      private static var COL_SNOW:uint = 0xBFE3FF;
      private static var COL_POS:uint = 0x9FD894;
      private static var COL_NEG:uint = 0xFF8A80;

      public function SHUnfreezePanel()
      {
         super();
         visible = true;
         this.addEventListener(MouseEvent.MOUSE_WHEEL, this.onWheel);
      }

      override protected function configUI() : void
      {
         super.configUI();
         if(stage != null)
         {
            stage.scaleMode = StageScaleMode.NO_SCALE;
            stage.align = StageAlign.TOP_LEFT;
         }
         this.buildUi();
         this.centerOnScreen();
         this.ping("configUI");
      }

      private function ping(tag:String) : void
      {
         if(this.onDebugPing != null)
         {
            this.onDebugPing(tag);
         }
         else if(this._pingPending == null)
         {
            this._pingPending = tag;
         }
      }

      private function setConnLost() : void
      {
         if(this._status != null)
         {
            this._status.htmlText = "<font color=\'#FF8A80\'>клик не дошёл до python - смотри python.log (WGSH_UNFR)</font>";
         }
      }

      private function centerOnScreen() : void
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
         this._rootBox.x = Math.max(4, Math.floor((sw - PANEL_W) / 2));
         this._rootBox.y = Math.max(30, Math.floor((sh - (HEADER_H + BODY_H + FOOTER_H)) / 2) - 20);
      }

      // ============================ drag ============================

      private function onDragStart(e:MouseEvent) : void
      {
         if(e.target is DisplayObject && e.target.buttonMode)
         {
            return;
         }
         if(e.localY > HEADER_H)
         {
            return;
         }
         this._dragging = true;
         this._dragOffX = this._rootBox.x - e.stageX;
         this._dragOffY = this._rootBox.y - e.stageY;
         if(stage != null)
         {
            stage.addEventListener(MouseEvent.MOUSE_MOVE, this.onDragMove);
            stage.addEventListener(MouseEvent.MOUSE_UP, this.onDragEnd);
         }
      }

      private function onDragMove(e:MouseEvent) : void
      {
         if(!this._dragging)
         {
            return;
         }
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
         catch(err:Error)
         {
         }
         this._rootBox.x = Math.max(0, Math.min(sw - PANEL_W, e.stageX + this._dragOffX));
         this._rootBox.y = Math.max(0, Math.min(sh - 80, e.stageY + this._dragOffY));
      }

      private function onDragEnd(e:MouseEvent) : void
      {
         this._dragging = false;
         if(stage != null)
         {
            stage.removeEventListener(MouseEvent.MOUSE_MOVE, this.onDragMove);
            stage.removeEventListener(MouseEvent.MOUSE_UP, this.onDragEnd);
         }
      }

      // ============================ helpers ============================

      private function mkText(parent:Sprite, x:int, y:int, w:int, size:int, color:uint, bold:Boolean = false, h:int = 0) : TextField
      {
         var tf:TextField = new TextField();
         tf.x = x;
         tf.y = y;
         tf.width = w;
         tf.height = h > 0 ? h : size + 8;
         tf.selectable = false;
         tf.mouseEnabled = false;
         tf.defaultTextFormat = new TextFormat("_sans", size, color, bold);
         parent.addChild(tf);
         return tf;
      }

      private function drawSnowflake(g:Sprite, cx:Number, cy:Number, r:Number, color:uint, thick:Number = 1.4) : void
      {
         var i:int = 0;
         var ang:Number = 0;
         var dx:Number = 0;
         var dy:Number = 0;
         g.graphics.lineStyle(thick, color);
         for(i = 0; i < 6; i++)
         {
            ang = Math.PI / 3 * i;
            dx = Math.cos(ang) * r;
            dy = Math.sin(ang) * r;
            g.graphics.moveTo(cx, cy);
            g.graphics.lineTo(cx + dx, cy + dy);
            g.graphics.moveTo(cx + dx * 0.55, cy + dy * 0.55);
            g.graphics.lineTo(cx + dx * 0.55 + Math.cos(ang + 2.2) * r * 0.22, cy + dy * 0.55 + Math.sin(ang + 2.2) * r * 0.22);
            g.graphics.moveTo(cx + dx * 0.55, cy + dy * 0.55);
            g.graphics.lineTo(cx + dx * 0.55 + Math.cos(ang - 2.2) * r * 0.22, cy + dy * 0.55 + Math.sin(ang - 2.2) * r * 0.22);
         }
         g.graphics.drawCircle(cx, cy, r * 0.18);
      }

      private function mkBadge(parent:Sprite, x:int, y:int, kind:String, count:int) : Sprite
      {
         var b:Sprite = new Sprite();
         var w:int = kind == "clean" ? 64 : (kind == "all" ? 96 : 58);
         var h:int = 20;
         var bg:uint = kind == "clean" ? 0x274022 : 0x1D3A52;
         var line:uint = kind == "clean" ? 0x4A7A44 : 0x3F6B94;
         b.graphics.beginFill(bg);
         b.graphics.lineStyle(1, line);
         b.graphics.drawRoundRect(0, 0, w, h, 10, 10);
         b.graphics.endFill();
         b.x = x - w;
         b.y = y;
         b.mouseChildren = false;
         b.mouseEnabled = false;
         if(kind == "clean")
         {
            this.mkText(b, 0, 3, w, 11, COL_POS).htmlText = "<p align=\'center\'>ЧИСТО</p>";
         }
         else if(kind == "all")
         {
            this.mkText(b, 16, 3, w - 16, 11, COL_SNOW).htmlText = "<p align=\'center\'>ВСЯ ТЕХНИКА</p>";
            this.drawSnowflake(b, 10, h / 2, 5, COL_SNOW);
         }
         else
         {
            this.mkText(b, 14, 3, w - 14, 11, COL_SNOW).htmlText = "<p align=\'center\'>" + count + "</p>";
            this.drawSnowflake(b, 10, h / 2, 5, COL_SNOW);
         }
         parent.addChild(b);
         return b;
      }

      private function mkButton(parent:Sprite, x:int, y:int, w:int, h:int, label:String, handler:Function, hoverTag:String = null) : Sprite
      {
         var self:SHUnfreezePanel = this;
         var b:Sprite = new Sprite();
         b.graphics.beginFill(0x173247);
         b.graphics.lineStyle(1, 0x2F6A94);
         b.graphics.drawRoundRect(0, 0, w, h, 6, 6);
         b.graphics.endFill();
         b.x = x;
         b.y = y;
         b.buttonMode = true;
         b.mouseChildren = false;
         var t:TextField = this.mkText(b, 0, Math.floor((h - 16) / 2), w, 12, 0xBFE3FF);
         t.htmlText = "<p align=\'center\'>" + label + "</p>";
         b.addEventListener(MouseEvent.CLICK, function(e:MouseEvent) : void
         {
            handler();
         });
         b.addEventListener(MouseEvent.MOUSE_DOWN, function(e:MouseEvent) : void
         {
            if(hoverTag != null)
            {
               self.ping("md:" + hoverTag);
            }
         });
         b.addEventListener(MouseEvent.ROLL_OVER, function(e:MouseEvent) : void
         {
            b.graphics.clear();
            b.graphics.beginFill(0x1E4B6B);
            b.graphics.lineStyle(1, 0x2F6A94);
            b.graphics.drawRoundRect(0, 0, w, h, 6, 6);
            b.graphics.endFill();
            if(hoverTag != null)
            {
               self.ping("hover:" + hoverTag);
            }
         });
         b.addEventListener(MouseEvent.ROLL_OUT, function(e:MouseEvent) : void
         {
            b.graphics.clear();
            b.graphics.beginFill(0x173247);
            b.graphics.lineStyle(1, 0x2F6A94);
            b.graphics.drawRoundRect(0, 0, w, h, 6, 6);
            b.graphics.endFill();
         });
         parent.addChild(b);
         return b;
      }

      private function addHoverStrip(parent:Sprite, x:int, y:int, w:int, h:int) : Sprite
      {
         var s:Sprite = new Sprite();
         s.graphics.beginFill(COL_ROW_HL, 0);
         s.graphics.drawRoundRect(0, 0, w, h, 4, 4);
         s.graphics.endFill();
         s.x = x;
         s.y = y;
         s.buttonMode = true;
         s.mouseChildren = false;
         s.addEventListener(MouseEvent.ROLL_OVER, function(e:MouseEvent) : void
         {
            s.graphics.clear();
            s.graphics.beginFill(COL_ROW_HL, 0.55);
            s.graphics.drawRoundRect(0, 0, w, h, 4, 4);
            s.graphics.endFill();
         });
         s.addEventListener(MouseEvent.ROLL_OUT, function(e:MouseEvent) : void
         {
            s.graphics.clear();
            s.graphics.beginFill(COL_ROW_HL, 0);
            s.graphics.drawRoundRect(0, 0, w, h, 4, 4);
            s.graphics.endFill();
         });
         parent.addChild(s);
         return s;
      }

      // ============================ ui frame ============================

      private function buildUi() : void
      {
         var self:SHUnfreezePanel = this;
         this._rootBox = new Sprite();
         addChild(this._rootBox);
         this._rootBox.graphics.beginFill(COL_BG, 0.97);
         this._rootBox.graphics.lineStyle(1, 0x2A3140);
         this._rootBox.graphics.drawRoundRect(0, 0, PANEL_W, HEADER_H + BODY_H + FOOTER_H, 10, 10);
         this._rootBox.graphics.endFill();
         this._rootBox.addEventListener(MouseEvent.MOUSE_DOWN, this.onDragStart);

         this.drawSnowflake(this._rootBox, 26, HEADER_H / 2, 11, COL_SNOW, 1.6);
         var title:TextField = this.mkText(this._rootBox, 46, 10, 380, 20, 0xF0B429, true, 28);
         title.htmlText = "Разморозка состава";
         var hint:TextField = this.mkText(this._rootBox, 46, 38, 460, 10, COL_DIM, false, 16);
         hint.htmlText = "Снежинка у бойца = замороженная техника. Клик по бойцу — список танков.";

         this.mkButton(this._rootBox, PANEL_W - 96, 12, 46, 26, "Обнов.", function() : void
         {
            self.ping("btn:refresh");
            if(self.onRefresh != null)
            {
               self.onRefresh();
            }
            else
            {
               self.setConnLost();
            }
         });
         this.mkButton(this._rootBox, PANEL_W - 42, 12, 30, 26, "X", function() : void
         {
            self.ping("btn:close");
            if(self.onClosePanel != null)
            {
               self.onClosePanel();
            }
            else
            {
               self.setConnLost();
            }
         });

         this._priceTf = this.mkText(this._rootBox, 12, HEADER_H + BODY_H + 3, PANEL_W - 24, 10, COL_SNOW, false, 16);
         this._status = this.mkText(this._rootBox, 12, HEADER_H + BODY_H + 20, PANEL_W - 24, 10, COL_DIM, false, 16);

         // скролл как в SHPointsPanel: scrollRect на самой _body (проверенно работает)
         this._body = new Sprite();
         this._body.x = 0;
         this._body.y = BODY_Y;
         this._body.scrollRect = new Rectangle(0, 0, PANEL_W, BODY_H);
         this._rootBox.addChild(this._body);
      }

      // ============================ data ============================

      public function as_setData(data:Object) : void
      {
         this._lastData = data;
         if(this._pingPending != null)
         {
            var pp:String = this._pingPending;
            this._pingPending = null;
            this.ping(pp);
         }
         this.renderAll(data);
      }

      private function pendKey(spa:Object, cd:Object) : String
      {
         return "" + spa + ":" + (cd == null ? "all" : "" + cd);
      }

      private function renderAll(data:Object) : void
      {
         if(this._body == null)
         {
            return;
         }
         if(this._open == null)
         {
            this._open = {};
         }
         if(this._pending == null)
         {
            this._pending = {};
         }
         while(this._body.numChildren > 0)
         {
            this._body.removeChildAt(0);
         }
         var y:int = 8;
         var players:Array = data != null && data.players != null ? data.players as Array : null;
         if(data == null || data.in_room != true || players == null || players.length == 0)
         {
            var note:String = data != null && data.note != null ? "" + data.note : "Нет данных. Зайди в комнату состава вылазки.";
            this.mkText(this._body, 14, y + 4, PANEL_W - 28, 12, COL_DIM, false, 34).htmlText = note;
            this._contentBottom = y + 40;
            this.applyScroll();
            this._status.htmlText = "обновляется само";
            this.renderPrice(data);
            return;
         }
         var i:int = 0;
         var j:int = 0;
         for(i = 0; i < players.length; i++)
         {
            var p:Object = players[i];
            var spaId:Number = Number(p.spa_id);
            var isMe:Boolean = p.is_me == true;
            var allFrozen:Boolean = p.all_frozen == true;
            var frozen:Array = p.frozen != null ? p.frozen as Array : [];
            var count:int = int(Number(p.count));
            var isOpen:Boolean = this._open["" + spaId] == true;

            var strip:Sprite = this.addHoverStrip(this._body, 6, y, PANEL_W - 12, ROW_H);
            var rowY:int = y + 8;

            var nick:TextField = this.mkText(this._body, 22, rowY, 300, 13, isMe ? COL_ACC : COL_TEXT, isMe);
            nick.htmlText = "" + p.name + (isMe ? " <font color=\'#5AD1FF\' size=\'10\'>(я)</font>" : "");

            if(allFrozen)
            {
               this.mkBadge(this._body, PANEL_W - 24, rowY - 3, "all", 0);
            }
            else if(count > 0)
            {
               this.mkBadge(this._body, PANEL_W - 24, rowY - 3, "snow", count);
            }
            else
            {
               this.mkBadge(this._body, PANEL_W - 24, rowY - 3, "clean", 0);
            }

            // стрелка раскрытия
            var ch:TextField = this.mkText(this._body, 8, rowY - 1, 14, 12, COL_DIM);
            ch.htmlText = isOpen ? "-" : "+";

            var clickRow:Function = this.makeToggle(spaId);
            strip.addEventListener(MouseEvent.CLICK, clickRow);

            y += ROW_H;
            if(isOpen && (allFrozen || count > 0))
            {
               for(j = 0; j < frozen.length; j++)
               {
                  var v:Object = frozen[j];
                  var cd:Number = Number(v.cd);
                  var vehY:int = y + 4;
                  // полоса НЕ заходит под кнопку (кнопка с x=PANEL_W-166)
                  var vehStrip:Sprite = this.addHoverStrip(this._body, 18, vehY, PANEL_W - 166 - 18 - 8, 26);
                  vehStrip.buttonMode = false;
                  var dot:TextField = this.mkText(this._body, 26, vehY + 5, 16, 11, COL_DIM);
                  dot.htmlText = "&#183;";
                  var vname:TextField = this.mkText(this._body, 40, vehY + 4, 380, 12, COL_DIM);
                  vname.htmlText = "" + v.name;

                  var busyKey:String = this.pendKey(spaId, cd);
                  if(this._pending[busyKey] == true)
                  {
                     var bt:TextField = this.mkText(this._body, PANEL_W - 160, vehY + 4, 130, 11, COL_DIM);
                     bt.htmlText = "<p align=\'center\'>размораживается...</p>";
                  }
                  else
                  {
                     this.mkButton(this._body, PANEL_W - 166, vehY, 140, 24, "Разморозить", this.makeUnfreezeOne(spaId, cd), "veh:" + cd);
                  }
                  y += 30;
               }
               var allKey:String = this.pendKey(spaId, null);
               if(this._pending[allKey] == true)
               {
                  var at:TextField = this.mkText(this._body, 26, y + 4, PANEL_W - 52, 11, COL_DIM);
                  at.htmlText = "<p align=\'center\'>размораживается вся техника...</p>";
                  y += 26;
               }
               else
               {
                  this.mkButton(this._body, 26, y + 4, 180, 24, "Разморозить ВСЁ", this.makeUnfreezeAll(spaId), "all:" + spaId);
                  y += 34;
               }
            }
         }
         this._contentBottom = y + 12;
         this.applyScroll();
         this._status.htmlText = "обновлено: " + (data.updated_at != null ? data.updated_at : "-") +
            "  ·  бойцов в комнате: " + players.length + "  ·  обновляется само";
         this.renderPrice(data);
      }

      private function renderPrice(data:Object) : void
      {
         if(this._priceTf == null)
         {
            return;
         }
         var txt:String = "";
         var pl:Array = data != null && data.price_lines != null ? data.price_lines as Array : null;
         if(pl != null && pl.length > 0)
         {
            txt = pl.slice(0, 3).join("  ·  ");
         }
         else if(data != null && data.clan_ir != null)
         {
            txt = "ремресурс клана: " + data.clan_ir + "  ·  цена разморозки загружается...";
         }
         else
         {
            txt = "цена разморозки: загружается...";
         }
         this._priceTf.htmlText = txt;
      }

      private function makeToggle(spaId:Number) : Function
      {
         var self:SHUnfreezePanel = this;
         return function(e:MouseEvent) : void
         {
            self.ping("btn:toggle:" + spaId);
            var key:String = "" + spaId;
            self._open[key] = !self._open[key];
            if(self._lastData != null)
            {
               self.renderAll(self._lastData);
            }
         };
      }

      private function makeUnfreezeOne(spaId:Number, cd:Number) : Function
      {
         var self:SHUnfreezePanel = this;
         return function(e:MouseEvent) : void
         {
            self.ping("btn:veh:" + cd);
            self._pending[self.pendKey(spaId, cd)] = true;
            if(self.onUnfreezeOne != null)
            {
               self.onUnfreezeOne(spaId, cd);
            }
            else
            {
               self.setConnLost();
            }
            if(self._lastData != null)
            {
               self.renderAll(self._lastData);
            }
         };
      }

      private function makeUnfreezeAll(spaId:Number) : Function
      {
         var self:SHUnfreezePanel = this;
         return function(e:MouseEvent) : void
         {
            self.ping("btn:all:" + spaId);
            self._pending[self.pendKey(spaId, null)] = true;
            if(self.onUnfreezeAll != null)
            {
               self.onUnfreezeAll(spaId);
            }
            else
            {
               self.setConnLost();
            }
            if(self._lastData != null)
            {
               self.renderAll(self._lastData);
            }
         };
      }

      // ============================ scroll ============================

      private function applyScroll() : void
      {
         var maxScroll:Number = Math.max(0, this._contentBottom - BODY_H);
         if(this._scrollY > maxScroll)
         {
            this._scrollY = maxScroll;
         }
         if(this._scrollY < 0)
         {
            this._scrollY = 0;
         }
         if(this._body != null && this._body.scrollRect != null)
         {
            var r:Rectangle = this._body.scrollRect;
            r.y = this._scrollY;
            this._body.scrollRect = r;
         }
      }

      private function onWheel(e:MouseEvent) : void
      {
         var maxScroll:Number = Math.max(0, this._contentBottom - BODY_H);
         if(maxScroll <= 0)
         {
            return;
         }
         this._scrollY += e.delta > 0 ? -40 : 40;
         this.applyScroll();
      }
   }
}
