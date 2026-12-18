package
{
   import flash.display.Bitmap;
   import flash.display.BitmapData;
   import flash.display.Loader;
   import flash.display.Sprite;
   import flash.display.StageAlign;
   import flash.display.StageScaleMode;
   import flash.events.Event;
   import flash.events.FocusEvent;
   import flash.events.IOErrorEvent;
   import flash.events.KeyboardEvent;
   import flash.events.MouseEvent;
   import flash.geom.Matrix;
   import flash.geom.Rectangle;
   import flash.net.URLRequest;
   import flash.text.TextField;
   import flash.text.TextFieldType;
   import flash.text.TextFormat;
   import flash.utils.ByteArray;
   import App;
   import net.wg.infrastructure.base.AbstractView;

   public class CamoEditorPanel extends AbstractView
   {
      public var onPickImage:Function = null;
      public var onSetMode:Function = null;
      public var onSelectFace:Function = null;
      public var onAssignImage:Function = null;
      public var onRequestImageFile:Function = null;
      public var onImageStart:Function = null;
      public var onImageChunk:Function = null;
      public var onImageEnd:Function = null;
      public var onSelectCamo:Function = null;
      public var onSelectZone:Function = null;
      public var onSetParam:Function = null;
      public var onSetBake:Function = null;
      public var onCopyToAllZones:Function = null;
      public var onApply:Function = null;
      public var onSave:Function = null;
      public var onReset:Function = null;
      public var onClosePanel:Function = null;

      private static var W:int = 1060;
      private static var H:int = 660;
      private static var COL_BG:uint = 0x14161C;
      private static var COL_TEXT:uint = 0xDFE6F0;
      private static var COL_DIM:uint = 0x8B95A7;
      private static var COL_ACC:uint = 0x5AD1FF;
      private static var COL_POS:uint = 0x9FD894;
      private static var COL_HL:uint = 0x1D2B3A;
      private static var COL_BTN:uint = 0x173247;
      private static var COL_BTN_ACTIVE:uint = 0x1E4B6B;
      private static var COL_LINE:uint = 0x2F6A94;

      private static var LIST_X:int = 12;
      private static var LIST_W:int = 270;
      private static var PREV_X:int = 294;
      private static var PREV_W:int = 330;
      private static var CTRL_X:int = 636;
      private static var MOCK_W:int = 320;
      private static var MOCK_H:int = 130;
      private static var CTRL_W:int = 412;
      private static var BODY_Y:int = 52;
      private static var SEND_CHUNK:int = 256 * 1024;   // base64-кусок AS3 -> python

      private var _listContent:Sprite = null;
      private var _listScrollY:Number = 0;
      private var _listBottom:Number = 0;
      private var _imgContent:Sprite = null;
      private var _imgScrollY:Number = 0;
      private var _imgBottom:Number = 0;
      private var _imgNames:Array = [];
      private var _previewHolder:Sprite = null;
      private var _previewNote:TextField = null;
      private var _dragWin:Boolean = false;
      private var _status:TextField = null;
      private var _lastData:Object = null;
      private var _busy:TextField = null;
      private var _tankName:TextField = null;
      private var _imageName:TextField = null;
      private var _zoneBtns:Object = {};
      private var _paramLabels:Object = {};
      private var _sliders:Object = {};
      private var _dragKey:String = null;
      private var _lastPreviewB64:String = null;
      private var _previewBmp:BitmapData = null;
      private var _previewFill:Sprite = null;
      private var _lastCamosVer:int = -1;
      private var _lastSelected:int = -99999;
      private var _lastImagesSig:String = null;
      private var _mockYaw:Number = 0.7;
      private var _mockHover:String = null;
      private var _mockDragDown:Boolean = false;
      private var _mockDownX:Number = 0;
      private var _mockDownYaw:Number = 0;
      private var _mockMoved:Boolean = false;
      private var _mockHoverDirty:Boolean = false;
      private var _mockQuads:Array = [];
      private var _mockWidget:Sprite = null;
      private var _modeWholeBtn:Sprite = null;
      private var _modeFacesBtn:Sprite = null;
      private var _fileBuf:Object = null;

      public function CamoEditorPanel()
      {
         super();
         visible = true;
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
         x = Math.round((sw - W) / 2);
         y = Math.round((sh - H) / 2);
      }

      // ------------------------------------------------------------- UI helpers

      private function mkText(parent:Sprite, x:int, y:int, w:int, size:int, color:uint, bold:Boolean = false) : TextField
      {
         var tf:TextField = new TextField();
         tf.x = x;
         tf.y = y;
         tf.width = w;
         tf.height = size + 8;
         tf.selectable = false;
         tf.mouseEnabled = false;
         tf.defaultTextFormat = new TextFormat("_sans", size, color, bold);
         parent.addChild(tf);
         return tf;
      }

      private function mkButton(parent:Sprite, x:int, y:int, w:int, h:int, label:String, handler:Function, active:Boolean = false) : Sprite
      {
         var b:Sprite = new Sprite();
         var bg:uint = active ? COL_BTN_ACTIVE : COL_BTN;
         b.graphics.beginFill(bg);
         b.graphics.lineStyle(1, COL_LINE);
         b.graphics.drawRoundRect(0, 0, w, h, 6, 6);
         b.graphics.endFill();
         b.x = x;
         b.y = y;
         b.buttonMode = true;
         b.mouseChildren = false;
         var t:TextField = this.mkText(b, 0, Math.floor((h - 16) / 2), w, 12, 0xBFE3FF);
         t.htmlText = "<p align=\'center\'>" + this.escape(label) + "</p>";
         var self:CamoEditorPanel = this;
         b.addEventListener(MouseEvent.CLICK, function(ev:MouseEvent) : void
         {
            handler.call(self);
         });
         parent.addChild(b);
         return b;
      }

      private function escape(s:String) : String
      {
         // однопроходная замена всех вхождений; & первым, чтобы не задвоить
         // (& в &amp; снова ловился бы циклом while -> бесконечный рост строки)
         var r:String = s.split("&").join("&amp;");
         r = r.split("<").join("&lt;");
         r = r.split(">").join("&gt;");
         return r;
      }

      private function setButtonActive(b:Sprite, active:Boolean) : void
      {
         b.graphics.clear();
         b.graphics.beginFill(active ? COL_BTN_ACTIVE : COL_BTN);
         b.graphics.lineStyle(1, COL_LINE);
         b.graphics.drawRoundRect(0, 0, b.width, b.height, 6, 6);
         b.graphics.endFill();
      }

      // ------------------------------------------------------------- build

      private function buildUi() : void
      {
         var bg:Sprite = new Sprite();
         bg.graphics.beginFill(COL_BG, 0.97);
         bg.graphics.lineStyle(1, COL_LINE);
         bg.graphics.drawRoundRect(0, 0, W, H, 10, 10);
         bg.graphics.endFill();
         this.addChild(bg);
         bg.addEventListener(MouseEvent.MOUSE_DOWN, this.swallowDown);

         this.mkText(this, 16, 10, 400, 16, COL_ACC, true).text = "Свой камуфляж";
         this._tankName = this.mkText(this, 180, 12, 620, 13, COL_DIM);
         this.mkButton(this, W - 40, 8, 30, 22, "X", this.doClose);

         // перетаскивание окна за шапку (полоса над контентом, до кнопки X)
         var hdr:Sprite = new Sprite();
         hdr.graphics.beginFill(0xFFFFFF, 0);
         hdr.graphics.drawRect(0, 0, W - 46, 42);
         hdr.graphics.endFill();
         hdr.buttonMode = true;
         this.addChild(hdr);
         var self:CamoEditorPanel = this;
         hdr.addEventListener(MouseEvent.MOUSE_DOWN, function(ev:MouseEvent) : void
         {
            self._dragWin = true;
            self.startDrag();
         });
         this.stage.addEventListener(MouseEvent.MOUSE_UP, function(ev:MouseEvent) : void
         {
            if(self._dragWin)
            {
               self._dragWin = false;
               self.stopDrag();
            }
         });

         // ---- колонка списка камуфляжей
         this.mkText(this, LIST_X, BODY_Y, LIST_W, 12, COL_DIM).text = "Камуфляжи танка:";
         this._listContent = new Sprite();
         this._listContent.x = LIST_X;
         this._listContent.y = BODY_Y + 18;
         var listMask:Sprite = new Sprite();
         listMask.graphics.beginFill(0xFFFFFF);
         listMask.graphics.drawRect(0, 0, LIST_W, H - BODY_Y - 30);
         listMask.graphics.endFill();
         listMask.x = this._listContent.x;
         listMask.y = this._listContent.y;
         listMask.mouseEnabled = false;
         this.addChild(this._listContent);
         this.addChild(listMask);
         this._listContent.mask = listMask;
         this.addEventListener(MouseEvent.MOUSE_WHEEL, this.onWheel);

         // ---- превью + файлы
         this.mkText(this, PREV_X, BODY_Y, 110, 12, COL_DIM).text = "Превью:";
         this._modeWholeBtn = this.mkButton(this, PREV_X + 116, BODY_Y - 2, 60, 18, "Целиком", this.makeModeHandler("whole"));
         this._modeFacesBtn = this.mkButton(this, PREV_X + 180, BODY_Y - 2, 88, 18, "По сторонам", this.makeModeHandler("faces"));
         this._previewHolder = new Sprite();
         this._previewHolder.x = PREV_X;
         this._previewHolder.y = BODY_Y + 18;
         var ph:Sprite = new Sprite();
         ph.graphics.beginFill(0x0E1015);
         ph.graphics.lineStyle(1, 0x24303E);
         ph.graphics.drawRect(0, 0, 320, 170);
         ph.graphics.endFill();
         this._previewHolder.addChild(ph);
         this._previewFill = new Sprite();
         this._previewHolder.addChild(this._previewFill);
         var phNote:TextField = this.mkText(this._previewHolder, 8, 80, 304, 11, COL_DIM);
         phNote.htmlText = "<p align=\'center\'>нет картинки</p>";
         phNote.name = "phNote";
         this._previewNote = phNote;
         this.addChild(this._previewHolder);
         this._busy = this.mkText(this, PREV_X, BODY_Y + 196, PREV_W, 12, 0xFFD700, true);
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

         this.mkText(this, PREV_X, BODY_Y + 386, PREV_W, 12, COL_DIM).text = "Картинки из папки camo_editor\\images:";
         this.mkButton(this, PREV_X + PREV_W - 78, BODY_Y + 382, 78, 18, "Обновить", this.callRefresh);
         this._imgContent = new Sprite();
         this._imgContent.x = PREV_X;
         this._imgContent.y = BODY_Y + 404;
         var imgMask:Sprite = new Sprite();
         imgMask.graphics.beginFill(0xFFFFFF);
         imgMask.graphics.drawRect(0, 0, PREV_W, H - 28 - BODY_Y - 404);
         imgMask.graphics.endFill();
         imgMask.x = this._imgContent.x;
         imgMask.y = this._imgContent.y;
         imgMask.mouseEnabled = false;
         this.addChild(this._imgContent);
         this.addChild(imgMask);
         this._imgContent.mask = imgMask;

         // ---- колонка управления
         // (нативный диалог файлов в Scaleform этого клиента сломан —
         // «Не найден сетевой путь», поэтому только папка images)
         this.mkText(this, CTRL_X, BODY_Y + 6, 220, 12, COL_DIM).text = "Выбери картинку из списка ниже:";
         this._imageName = this.mkText(this, CTRL_X + 228, BODY_Y + 6, CTRL_W - 228, 11, COL_DIM);
         this._imageName.text = "";

         this.mkText(this, CTRL_X, BODY_Y + 36, 200, 12, COL_DIM).text = "Зона:";
         this._zoneBtns = {
            "hull": this.mkButton(this, CTRL_X, BODY_Y + 52, 92, 24, "Корпус", this.makeZoneHandler("hull")),
            "turret": this.mkButton(this, CTRL_X + 98, BODY_Y + 52, 92, 24, "Башня", this.makeZoneHandler("turret")),
            "gun": this.mkButton(this, CTRL_X + 196, BODY_Y + 52, 92, 24, "Орудие", this.makeZoneHandler("gun"))
         };
         this.mkButton(this, CTRL_X + 296, BODY_Y + 52, 116, 24, "На все зоны", this.callCopyAll);

         var sy:int = BODY_Y + 90;
         this.mkSlider(CTRL_X, sy, "Масштаб X", "scale_x", 0.05, 10, 1, true);
         this.mkSlider(CTRL_X, sy + 30, "Масштаб Y", "scale_y", 0.05, 10, 1, true);
         this.mkSlider(CTRL_X, sy + 60, "Сдвиг X", "offset_x", -3, 3, 0, true);
         this.mkSlider(CTRL_X, sy + 90, "Сдвиг Y", "offset_y", -3, 3, 0, true);
         this.mkSlider(CTRL_X, sy + 120, "Поворот, °", "rotation", 0, 360, 0, true);
         this.mkSlider(CTRL_X, sy + 152, "Прозрачность фото", "opacity", 0, 1, 1, false);

         var fy:int = sy + 186;
         this.mkButton(this, CTRL_X, fy, 130, 26, "Зеркало Horiz", this.makeFlipHandler("flip_h"));
         this.mkButton(this, CTRL_X + 138, fy, 130, 26, "Зеркало Vert", this.makeFlipHandler("flip_v"));

         var by2:int = fy + 36;
         this.mkButton(this, CTRL_X, by2, 120, 30, "Сбросить", this.callReset);
         this.mkButton(this, CTRL_X + 128, by2, 120, 30, "Сохранить", this.callSave);
         this.mkButton(this, CTRL_X + 256, by2, 156, 30, "Применить заново", this.callApply);

         this._status = this.mkText(this, 16, H - 28, W - 32, 12, COL_ACC);
         this._status.text = "";
      }

      private function swallowDown(ev:MouseEvent) : void
      {
         ev.stopPropagation();
      }

      // ------------------------------------------------------------- sliders

      private function mkSlider(x:int, y:int, label:String, key:String, minv:Number, maxv:Number, def:Number, live:Boolean) : void
      {
         var trackW:int = CTRL_W - 160;
         var holder:Sprite = new Sprite();
         holder.x = x;
         holder.y = y;
         this.addChild(holder);
         this._paramLabels[key] = this.mkText(holder, 0, 0, 220, 11, COL_TEXT);
         this._paramLabels[key].text = label + " (" + this.fmtVal(minv) + "…" + this.fmtVal(maxv) + "):";
         var track:Sprite = new Sprite();
         track.graphics.beginFill(0x0E1015);
         track.graphics.lineStyle(1, 0x24303E);
         track.graphics.drawRoundRect(0, 16, trackW, 10, 4, 4);
         track.graphics.endFill();
         holder.addChild(track);
         var thumb:Sprite = new Sprite();
         thumb.graphics.beginFill(COL_ACC);
         thumb.graphics.drawRoundRect(0, 0, 8, 18, 3, 3);
         thumb.graphics.endFill();
         track.addChild(thumb);
         // поле ввода цифр справа от дорожки: Enter или клик вне поля — применить
         var input:TextField = new TextField();
         input.x = trackW + 10;
         input.y = 12;
         input.width = 70;
         input.height = 18;
         input.type = TextFieldType.INPUT;
         input.selectable = true;
         input.mouseEnabled = true;
         input.border = true;
         input.borderColor = 0x24303E;
         input.background = true;
         input.backgroundColor = 0x0E1015;
         input.restrict = "0-9\\-.";
         input.maxChars = 9;
         input.defaultTextFormat = new TextFormat("_sans", 11, COL_TEXT);
         input.text = this.fmtVal(def);
         holder.addChild(input);
         var s:Object = {
            "key":key, "min":minv, "max":maxv, "track":track, "thumb":thumb,
            "value":def, "label":label, "live":live, "lastSent":0, "trackW":trackW,
            "input":input
         };
         this._sliders[key] = s;
         var self:CamoEditorPanel = this;
         thumb.addEventListener(MouseEvent.MOUSE_DOWN, function(ev:MouseEvent) : void
         {
            self.startSliderDrag(s, ev);
         });
         track.addEventListener(MouseEvent.MOUSE_DOWN, function(ev:MouseEvent) : void
         {
            self.startSliderDrag(s, ev);
         });
         input.addEventListener(FocusEvent.FOCUS_OUT, function(ev:FocusEvent) : void
         {
            self.applySliderInput(s, input);
         });
         input.addEventListener(KeyboardEvent.KEY_UP, function(ev:KeyboardEvent) : void
         {
            if(ev.keyCode == 13)
            {
               self.applySliderInput(s, input);
            }
         });
         this.positionThumb(s);
      }

      private function applySliderInput(s:Object, input:TextField) : void
      {
         var txt:String = input.text.replace(",", ".");
         var v:Number = parseFloat(txt);
         if(isNaN(v))
         {
            input.text = this.fmtVal(Number(s.value));
            return;
         }
         input.text = this.fmtVal(v);
         this.setSliderValue(s, v, true);
      }

      private function startSliderDrag(s:Object, ev:MouseEvent) : void
      {
         var self:CamoEditorPanel = this;
         var stageRef:Object = this.stage;
         if(stageRef == null)
         {
            return;
         }
         var move:Function = function(e:MouseEvent) : void
         {
            self.applySliderFromMouse(s);
         };
         var up:Function = function(e:MouseEvent) : void
         {
            stageRef.removeEventListener(MouseEvent.MOUSE_MOVE, move);
            stageRef.removeEventListener(MouseEvent.MOUSE_UP, up);
            self._dragKey = null;
            self.applySliderFromMouse(s);
         };
         this._dragKey = String(s.key);
         stageRef.addEventListener(MouseEvent.MOUSE_MOVE, move);
         stageRef.addEventListener(MouseEvent.MOUSE_UP, up);
         this.applySliderFromMouse(s);
      }

      private function applySliderFromMouse(s:Object, ev:MouseEvent = null) : void
      {
         if(this.stage == null)
         {
            return;
         }
         var lx:Number = (s.track as Sprite).mouseX;
         var ratio:Number = Math.max(0, Math.min(1, lx / Number(s.trackW)));
         var v:Number = Number(s.min) + ratio * (Number(s.max) - Number(s.min));
         this.setSliderValue(s, v, true);
      }

      private function setSliderValue(s:Object, v:Number, send:Boolean) : void
      {
         v = Math.max(Number(s.min), Math.min(Number(s.max), v));
         s.value = v;
         (this._paramLabels[s.key] as TextField).text = String(s.label) + " (" + this.fmtVal(Number(s.min)) + "…" + this.fmtVal(Number(s.max)) + "):";
         this.positionThumb(s);
         var inp:TextField = s.input != null ? s.input as TextField : null;
         if(inp != null && (this.stage == null || this.stage.focus != inp))
         {
            inp.text = this.fmtVal(v);
         }
         // локально обновляем параметры -> превью зоны реагирует мгновенно
         if(this._lastData != null)
         {
            var k:String = String(s.key);
            if(this._lastData.params != null && (k == "scale_x" || k == "scale_y" || k == "offset_x" || k == "offset_y" || k == "rotation"))
            {
               this._lastData.params[k] = v;
               this.redrawPreviewFill();
            }
            else if(k == "opacity" && this._lastData.bake != null)
            {
               this._lastData.bake.opacity = v;
            }
         }
         if(send)
         {
            var key:String = String(s.key);
            if(Boolean(s.live))
            {
               var now:int = new Date().time;
               if(now - int(s.lastSent) > 150)
               {
                  s.lastSent = now;
                  this.sendParam(key, v);
               }
            }
            else
            {
               this.sendParam(key, v);
            }
         }
      }

      private function positionThumb(s:Object) : void
      {
         var ratio:Number = (Number(s.value) - Number(s.min)) / (Number(s.max) - Number(s.min));
         ratio = Math.max(0, Math.min(1, ratio));
         (s.thumb as Sprite).x = Math.round(ratio * (Number(s.trackW) - 8));
      }

      private function fmtVal(v:Number) : String
      {
         var a:Number = Math.abs(v);
         if(a >= 10)
         {
            return String(Math.round(v));
         }
         return String(Math.round(v * 100) / 100);
      }

      private function sendParam(key:String, v:Number) : void
      {
         if(key == "opacity")
         {
            if(this.onSetBake != null)
            {
               this.onSetBake("opacity", v);
            }
         }
         else if(this.onSetParam != null)
         {
            this.onSetParam(key, v);
         }
      }

      // ------------------------------------------------------------- image input

      private function pickFromFolder(name:String) : void
      {
         if(this.onRequestImageFile == null)
         {
            this.setStatus("DAAPI: onRequestImageFile не привязан");
            return;
         }
         this.setStatus("Запрос файла: " + name);
         this._fileBuf = {"name":name, "total":-1, "parts":[]};
         this.onRequestImageFile(name);
      }

      public function as_imageFileChunk(name:String, idx:int, total:int, b64:String) : void
      {
         if(this._fileBuf == null || this._fileBuf.name != name)
         {
            this._fileBuf = {"name":name, "total":total, "parts":[]};
         }
         this._fileBuf.total = total;
         this._fileBuf.parts.push(Base64Codec.decode(b64));
         this.setStatus("Загрузка файла " + name + ": " + (idx + 1) + "/" + total);
         if(int(this._fileBuf.parts.length) >= int(total))
         {
            var bytes:ByteArray = new ByteArray();
            for(var i:int = 0; i < this._fileBuf.parts.length; i++)
            {
               var p:ByteArray = this._fileBuf.parts[i] as ByteArray;
               bytes.writeBytes(p);
            }
            var fname:String = String(this._fileBuf.name);
            this._fileBuf = null;
            bytes.position = 0;
            this.decodeImageBytes(bytes, fname);
         }
      }

      private function decodeImageBytes(bytes:ByteArray, name:String) : void
      {
         var self:CamoEditorPanel = this;
         var loader:Loader = new Loader();
         loader.contentLoaderInfo.addEventListener(Event.COMPLETE, function(ev:Event) : void
         {
            try
            {
               self.setStatus("Картинка декодирована, собираю PNG 512x512...");
               var bmp:Bitmap = loader.content as Bitmap;
               if(bmp == null || bmp.bitmapData == null)
               {
                  throw new Error("не изображение");
               }
               var src:BitmapData = bmp.bitmapData;
               // 512x512 для передачи (в рантайме нет компрессии — payload ~1 МБ),
               // python растянет до 1024x1024
               var canvas:BitmapData = new BitmapData(512, 512, true, 0);
               var m:Matrix = new Matrix();
               m.scale(512 / src.width, 512 / src.height);
               canvas.draw(src, m, null, null, null, true);
               var png:ByteArray = PngCodec.encode(canvas);
               if(png == null || png.length == 0)
               {
                  throw new Error("PNG encode пуст");
               }
               self.sendPngToPython(name, png);
            }
            catch(e:Error)
            {
               self.setStatus("Ошибка декодирования картинки: " + e.message);
            }
         });
         loader.contentLoaderInfo.addEventListener(IOErrorEvent.IO_ERROR, function(ev:IOErrorEvent) : void
         {
            self.setStatus("Ошибка чтения картинки: " + ev.text);
         });
         bytes.position = 0;
         loader.loadBytes(bytes);
      }

      private function sendPngToPython(name:String, png:ByteArray) : void
      {
         if(this.onImageStart == null || this.onImageChunk == null || this.onImageEnd == null)
         {
            this.setStatus("DAAPI: onImage* не привязаны");
            return;
         }
         png.position = 0;
         var b64:String = Base64Codec.encode(png);
         var total:int = Math.max(1, Math.ceil(b64.length / SEND_CHUNK));
         this.setStatus("Отправка пикселей в python (" + total + " частей)...");
         this.onImageStart(name, total);
         for(var i:int = 0; i < total; i++)
         {
            this.onImageChunk(b64.substr(i * SEND_CHUNK, SEND_CHUNK));
         }
         this.onImageEnd();
      }

      // ------------------------------------------------------------- handlers

      private function makeZoneHandler(zone:String) : Function
      {
         var self:CamoEditorPanel = this;
         return function() : void
         {
            if(self.onSelectZone != null)
            {
               self.onSelectZone(zone);
            }
         };
      }

      private function makeCamoRowHandler(cid:int) : Function
      {
         var self:CamoEditorPanel = this;
         return function(ev:MouseEvent) : void
         {
            if(self.onSelectCamo != null)
            {
               self.onSelectCamo(cid);
            }
         };
      }

      private function makeImgRowHandler(name:String) : Function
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
      }

      private function makeFlipHandler(key:String) : Function
      {
         var self:CamoEditorPanel = this;
         return function() : void
         {
            // текущее значение берём из состояния питона (не локальный toggle —
            // иначе после перезапуска с сохранённым flip кнопка рассинхронится)
            var cur:Boolean = self._lastData != null && self._lastData.bake != null && Boolean(self._lastData.bake[key]);
            if(self.onSetBake != null)
            {
               self.onSetBake(key, cur ? 0 : 1);
            }
         };
      }

      private function callCopyAll() : void
      {
         if(this.onCopyToAllZones != null)
         {
            this.onCopyToAllZones();
         }
      }

      private function callRefresh() : void
      {
         if(this.onPickImage != null)
         {
            this.onPickImage();
         }
      }

      private function callReset() : void
      {
         if(this.onReset != null)
         {
            this.onReset();
         }
      }

      private function callSave() : void
      {
         if(this.onSave != null)
         {
            this.onSave();
         }
      }

      private function callApply() : void
      {
         if(this.onApply != null)
         {
            this.onApply();
         }
      }

      private function doClose() : void
      {
         if(this.onClosePanel != null)
         {
            this.onClosePanel();
         }
      }

      private function setStatus(text:String) : void
      {
         this._status.text = text;
      }

      private function onWheel(ev:MouseEvent) : void
      {
         // скроллим список, над которым курсор: камуфляжи (левая колонка) или картинки
         if(this.mouseX >= PREV_X && this.mouseX < PREV_X + PREV_W)
         {
            this._imgScrollY = Math.max(0, Math.min(this._imgBottom, this._imgScrollY - ev.delta * 24));
            this._imgContent.y = BODY_Y + 348 - this._imgScrollY;
         }
         else
         {
            this._listScrollY = Math.max(0, Math.min(this._listBottom, this._listScrollY - ev.delta * 24));
            this._listContent.y = BODY_Y + 18 - this._listScrollY;
         }
      }

      // ------------------------------------------------------------- DAAPI entry points

      public function as_setState(state:Object) : void
      {
         if(state == null)
         {
            return;
         }
         this._lastData = state;
         try
         {
            this._tankName.text = String(state.tank != null ? state.tank : "—");
            this.renderCamoList(state.camos != null ? state.camos : [], int(state.selected), int(state.camosVer != null ? state.camosVer : 0));
            this.renderImageList(state.images != null ? state.images : []);
            this.renderPreview(state.preview);
            this.updateZoneButtons(String(state.activeZone != null ? state.activeZone : "hull"));
            this.updateParams(state.params, state.bake);
            this._imageName.text = String(state.imageName != null ? state.imageName : "");
            this.setStatus(String(state.status != null ? state.status : ""));
            this.updateModeButtons(String(state.mode != null ? state.mode : "whole"));
            this.redrawMock();
         }
         catch(e:Error)
         {
            this.setStatus("Ошибка отрисовки: " + e.message);
         }
      }

      public function as_setBusy(busy:Boolean, text:String) : void
      {
         this._busy.text = busy ? (text != null && text != "" ? text : "Обработка...") : "";
      }

      // ------------------------------------------------------------- render

      private function renderCamoList(camos:Array, selected:int, ver:int) : void
      {
         if(ver == this._lastCamosVer && selected == this._lastSelected)
         {
            return; // список не менялся — не пересоздаём строки на каждый пуш
         }
         this._lastCamosVer = ver;
         this._lastSelected = selected;
         while(this._listContent.numChildren > 0)
         {
            this._listContent.removeChildAt(0);
         }
         // прокрутку НЕ сбрасываем — пуши состояния не должны прыгать списком
         var y:int = 0;
         for(var i:int = 0; i < camos.length; i++)
         {
            var c:Object = camos[i];
            var row:Sprite = new Sprite();
            row.y = y;
            row.buttonMode = true;
            var isSel:Boolean = int(c.id) == selected;
            row.graphics.beginFill(isSel ? COL_HL : 0x000000, isSel ? 1 : 0.35);
            row.graphics.drawRoundRect(0, 0, LIST_W, 30, 4, 4);
            row.graphics.endFill();
            if(isSel)
            {
               row.graphics.lineStyle(1, COL_ACC);
               row.graphics.drawRoundRect(0, 0, LIST_W, 30, 4, 4);
               row.graphics.endFill();
            }
            var label:String = String(c.name != null ? c.name : "?");
            if(label.length > 30)
            {
               label = label.substr(0, 29) + "…";
            }
            var color:uint = isSel ? COL_ACC : (Boolean(c.edited) ? COL_POS : COL_TEXT);
            var t:TextField = this.mkText(row, 6, 2, LIST_W - 76, 11, color, Boolean(c.equipped));
            t.text = label;
            var tags:TextField = this.mkText(row, 6, 14, LIST_W - 12, 9, COL_DIM);
            var tagStr:String = "";
            if(Boolean(c.equipped))
            {
               tagStr += "[надет] ";
            }
            if(Boolean(c.edited))
            {
               tagStr += "[свой] ";
            }
            if(c.season != null && c.season != "")
            {
               tagStr += String(c.season);
            }
            tags.text = tagStr == "" ? " " : tagStr;
            row.addEventListener(MouseEvent.CLICK, this.makeCamoRowHandler(int(c.id)));
            this._listContent.addChild(row);
            y += 34;
         }
         this._listBottom = Math.max(0, y - (H - BODY_Y - 30) + 10);
         if(this._listScrollY > this._listBottom)
         {
            this._listScrollY = this._listBottom;
         }
         this._listContent.y = BODY_Y + 18 - this._listScrollY;
      }

      private function renderImageList(images:Array) : void
      {
         var sig:String = images.join("|");
         if(sig == this._lastImagesSig)
         {
            return;
         }
         this._lastImagesSig = sig;
         while(this._imgContent.numChildren > 0)
         {
            this._imgContent.removeChildAt(0);
         }
         this._imgNames = images;
         var y:int = 0;
         for(var i:int = 0; i < images.length; i++)
         {
            var name:String = String(images[i]);
            var row:Sprite = new Sprite();
            row.y = y;
            row.buttonMode = true;
            row.graphics.beginFill(0x000000, 0.35);
            row.graphics.drawRoundRect(0, 0, PREV_W, 20, 4, 4);
            row.graphics.endFill();
            var t:TextField = this.mkText(row, 6, 3, PREV_W - 12, 11, COL_TEXT);
            t.text = name.length > 42 ? name.substr(0, 41) + "…" : name;
            row.addEventListener(MouseEvent.CLICK, this.makeImgRowHandler(name));
            this._imgContent.addChild(row);
            y += 22;
         }
         if(images.length == 0)
         {
            var empty:TextField = this.mkText(this._imgContent, 4, 2, PREV_W - 8, 11, COL_DIM);
            empty.text = "Положи файлы в res_mods\\1.46.0.0\\camo_editor\\images\\";
            y = 22;
         }
         this._imgBottom = Math.max(0, y - (H - 28 - BODY_Y - 404) + 10);
         if(this._imgScrollY > this._imgBottom)
         {
            this._imgScrollY = this._imgBottom;
         }
         this._imgContent.y = BODY_Y + 348 - this._imgScrollY;
      }

      private function makeModeHandler(mode:String) : Function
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

      private function renderPreview(b64:Object) : void
      {
         var sig:String = b64 == null ? "" : String(b64);
         if(sig == this._lastPreviewB64)
         {
            this.redrawPreviewFill(); // текстура та же, но параметры зоны могли смениться
            return;
         }
         this._lastPreviewB64 = sig;
         // в holder: [0] — фоновый бокс, [1] — заливка UV; остальное — контент
         while(this._previewHolder.numChildren > 2)
         {
            this._previewHolder.removeChildAt(2);
         }
         if(sig == "")
         {
            this._previewBmp = null;
            this._previewFill.graphics.clear();
            this._previewHolder.addChild(this._previewNote);
            this._previewNote.visible = true;
            return;
         }
         var bytes:ByteArray = Base64Codec.decode(sig);
         if(bytes == null || bytes.length == 0)
         {
            this._previewBmp = null;
            this._previewFill.graphics.clear();
            this._previewHolder.addChild(this._previewNote);
            this._previewNote.visible = true;
            return;
         }
         var self:CamoEditorPanel = this;
         var loader:Loader = new Loader();
         loader.contentLoaderInfo.addEventListener(Event.COMPLETE, function(ev:Event) : void
         {
            try
            {
               var bmp:Bitmap = loader.content as Bitmap;
               if(bmp == null || bmp.bitmapData == null)
               {
                  throw new Error("не изображение");
               }
               self._previewBmp = bmp.bitmapData;
               self._previewNote.visible = false;
               self.redrawPreviewFill();
            }
            catch(e:Error)
            {
               self.setStatus("Ошибка превью: " + e.message);
            }
         });
         bytes.position = 0;
         loader.loadBytes(bytes);
      }

      // живое превью зоны UV: текстура тайлится/поворачивается/сдвигается
      // по текущим параметрам зоны — реагирует на ползунки мгновенно
      private function redrawPreviewFill() : void
      {
         var f:Sprite = this._previewFill;
         if(f == null)
         {
            return;
         }
         f.graphics.clear();
         if(this._previewBmp == null)
         {
            return;
         }
         var p:Object = this._lastData != null && this._lastData.params != null ? this._lastData.params : {};
         var sx:Number = p.scale_x != null ? Number(p.scale_x) : 1;
         var sy:Number = p.scale_y != null ? Number(p.scale_y) : 1;
         var ox:Number = p.offset_x != null ? Number(p.offset_x) : 0;
         var oy:Number = p.offset_y != null ? Number(p.offset_y) : 0;
         var rot:Number = p.rotation != null ? Number(p.rotation) * Math.PI / 180 : 0;
         var boxW:Number = 320;
         var boxH:Number = 280;
         var bmpW:Number = this._previewBmp.width;
         var bmpH:Number = this._previewBmp.height;
         var m:Matrix = new Matrix();
         // (Matrix — пост-умножение: к точке bitmap применяется снизу вверх)
         m.translate(boxW / 2, boxH / 2);
         m.rotate(rot);
         m.translate(ox * boxW, oy * boxH);
         m.scale(boxW / (sx * bmpW), boxH / (sy * bmpH));
         m.translate(-bmpW / 2, -bmpH / 2);
         f.graphics.beginBitmapFill(this._previewBmp, m, true, true);
         f.graphics.drawRect(0, 0, boxW, boxH);
         f.graphics.endFill();
      }

      private function updateZoneButtons(activeZone:String) : void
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
      }

      private function updateParams(params:Object, bake:Object) : void
      {
         if(params == null)
         {
            params = {};
         }
         if(bake == null)
         {
            bake = {};
         }
         this.updateSlider("scale_x", params.scale_x != null ? Number(params.scale_x) : 1, false);
         this.updateSlider("scale_y", params.scale_y != null ? Number(params.scale_y) : 1, false);
         this.updateSlider("offset_x", params.offset_x != null ? Number(params.offset_x) : 0, false);
         this.updateSlider("offset_y", params.offset_y != null ? Number(params.offset_y) : 0, false);
         this.updateSlider("rotation", params.rotation != null ? Number(params.rotation) : 0, false);
         this.updateSlider("opacity", bake.opacity != null ? Number(bake.opacity) : 1, false);
         this.redrawPreviewFill();
      }

      private function updateSlider(key:String, v:Number, send:Boolean) : void
      {
         if(this._dragKey != null && key == this._dragKey)
         {
            return; // слайдер тащат вручную — не сбрасываем пушем состояния
         }
         var s:Object = this._sliders[key];
         if(s == null)
         {
            return;
         }
         this.setSliderValue(s, v, send);
      }
   }
}

import flash.utils.ByteArray;
import flash.display.BitmapData;
import flash.geom.Rectangle;

class PngCodec
{
   private static var CRC_TABLE:Array = null;

   private static function makeCrcTable() : void
   {
      CRC_TABLE = [];
      for(var n:int = 0; n < 256; n++)
      {
         var c:uint = n;
         for(var k:int = 0; k < 8; k++)
         {
            c = (c & 1) ? (0xEDB88320 ^ (c >>> 1)) : (c >>> 1);
         }
         CRC_TABLE[n] = c;
      }
   }

   private static function crc32(bytes:ByteArray, start:int, len:int) : uint
   {
      if(CRC_TABLE == null)
      {
         makeCrcTable();
      }
      var c:uint = 0xFFFFFFFF;
      for(var i:int = 0; i < len; i++)
      {
         c = CRC_TABLE[(c ^ bytes[start + i]) & 0xFF] ^ (c >>> 8);
      }
      return (c ^ 0xFFFFFFFF) & 0xFFFFFFFF;
   }

   private static function writeChunk(out:ByteArray, tag:String, body:ByteArray) : void
   {
      out.writeUnsignedInt(body.length);
      out.writeUTFBytes(tag);
      out.writeBytes(body);
      var crcSrc:ByteArray = new ByteArray();
      crcSrc.writeUTFBytes(tag);
      crcSrc.writeBytes(body);
      out.writeUnsignedInt(crc32(crcSrc, 0, crcSrc.length));
   }

   private static function adler32(bytes:ByteArray, start:int, len:int) : uint
   {
      var a:uint = 1;
      var b:uint = 0;
      var i:int = 0;
      while(len > 0)
      {
         var t:int = len > 5552 ? 5552 : len;
         len -= t;
         for(var k:int = 0; k < t; k++)
         {
            a += bytes[start + i];
            b += a;
            i++;
         }
         a %= 65521;
         b %= 65521;
      }
      return ((b << 16) | a) & 0xFFFFFFFF;
   }

   // zlib-контейнер БЕЗ сжатия (stored-блоки) — в рантайме Scaleform нет
   // ни CompressionAlgorithm, ни BitmapData.encode; python декодирует как обычно
   private static function zlibStored(raw:ByteArray) : ByteArray
   {
      var out:ByteArray = new ByteArray();
      out.writeByte(0x78);
      out.writeByte(0x01);
      var pos:int = 0;
      var n:int = raw.length;
      while(pos < n)
      {
         var chunkLen:int = Math.min(65535, n - pos);
         var fin:int = pos + chunkLen >= n ? 1 : 0;
         out.writeByte(fin);
         out.writeByte(chunkLen & 0xFF);
         out.writeByte((chunkLen >> 8) & 0xFF);
         var nlen:int = (~chunkLen) & 0xFFFF;
         out.writeByte(nlen & 0xFF);
         out.writeByte((nlen >> 8) & 0xFF);
         out.writeBytes(raw, pos, chunkLen);
         pos += chunkLen;
      }
      var ad:uint = adler32(raw, 0, n);
      out.writeByte((ad >>> 24) & 0xFF);
      out.writeByte((ad >>> 16) & 0xFF);
      out.writeByte((ad >>> 8) & 0xFF);
      out.writeByte(ad & 0xFF);
      out.position = 0;
      return out;
   }

   public static function encode(bd:BitmapData) : ByteArray
   {
      var w:int = bd.width;
      var h:int = bd.height;
      var out:ByteArray = new ByteArray();
      out.writeByte(0x89);
      out.writeByte(0x50);
      out.writeByte(0x4E);
      out.writeByte(0x47);
      out.writeByte(0x0D);
      out.writeByte(0x0A);
      out.writeByte(0x1A);
      out.writeByte(0x0A);
      var ihdr:ByteArray = new ByteArray();
      ihdr.writeUnsignedInt(w);
      ihdr.writeUnsignedInt(h);
      ihdr.writeByte(8);
      ihdr.writeByte(6);
      ihdr.writeByte(0);
      ihdr.writeByte(0);
      ihdr.writeByte(0);
      writeChunk(out, "IHDR", ihdr);
      var px:Vector.<uint> = bd.getVector(new Rectangle(0, 0, w, h));
      var raw:ByteArray = new ByteArray();
      var y:int;
      var x:int;
      // один writeUnsignedInt на пиксель (big-endian: R,G,B,A) — в 4 раза
      // быстрее четырёх writeByte
      for(y = 0; y < h; y++)
      {
         raw.writeByte(0);
         var rowBase:int = y * w;
         for(x = 0; x < w; x++)
         {
            var p:uint = px[rowBase + x];
            raw.writeUnsignedInt((((p >> 16) & 0xFF) << 24) | (((p >> 8) & 0xFF) << 16) | ((p & 0xFF) << 8) | ((p >>> 24) & 0xFF));
         }
      }
      var idat:ByteArray = zlibStored(raw);
      writeChunk(out, "IDAT", idat);
      writeChunk(out, "IEND", new ByteArray());
      out.position = 0;
      return out;
   }
}

class Base64Codec
{
   private static const ALPHABET:String = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/=";

   public static function encode(bytes:ByteArray) : String
   {
      bytes.position = 0;
      var parts:Array = [];
      var buf:String = "";
      var n:int = bytes.length;
      var i:int = 0;
      var alp:String = ALPHABET;
      while(i < n)
      {
         var b0:int = bytes[i];
         var b1:int = i + 1 < n ? bytes[i + 1] : 0;
         var b2:int = i + 2 < n ? bytes[i + 2] : 0;
         buf += alp.charAt((b0 >> 2) & 63);
         buf += alp.charAt(((b0 & 3) << 4) | ((b1 >> 4) & 15));
         buf += i + 1 < n ? alp.charAt(((b1 & 15) << 2) | ((b2 >> 6) & 3)) : "=";
         buf += i + 2 < n ? alp.charAt(b2 & 63) : "=";
         i += 3;
         if(buf.length >= 4096)
         {
            parts.push(buf);
            buf = "";
         }
      }
      if(buf.length > 0)
      {
         parts.push(buf);
      }
      return parts.length == 1 ? String(parts[0]) : parts.join("");
   }

   private static var LUT:Array = null;

   private static function getLut() : Array
   {
      if(LUT == null)
      {
         LUT = [];
         for(var i:int = 0; i < 128; i++)
         {
            LUT[i] = -1;
         }
         for(i = 0; i < 64; i++)
         {
            LUT[ALPHABET.charCodeAt(i)] = i;
         }
      }
      return LUT;
   }

   public static function decode(src:String) : ByteArray
   {
      var out:ByteArray = new ByteArray();
      if(src == null || src.length == 0)
      {
         return out;
      }
      // статическая LUT + charCodeAt — на порядок быстрее charAt+Object
      var table:Array = getLut();
      var buffer:int = 0;
      var bits:int = 0;
      var n:int = src.length;
      for(var j:int = 0; j < n; j++)
      {
         var c:int = src.charCodeAt(j);
         if(c == 61 || c == 10 || c == 13)
         {
            continue;
         }
         var v:int = c < 128 ? int(table[c]) : -1;
         if(v < 0)
         {
            continue;
         }
         buffer = (buffer << 6) | v;
         bits = bits + 6;
         if(bits >= 8)
         {
            bits = bits - 8;
            out.writeByte((buffer >> bits) & 0xFF);
         }
      }
      out.position = 0;
      return out;
   }
}
