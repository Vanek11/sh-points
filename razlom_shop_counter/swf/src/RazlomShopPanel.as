package
{
   import flash.display.Sprite;
   import flash.display.StageAlign;
   import flash.display.StageScaleMode;
   import flash.events.MouseEvent;
   import flash.text.TextField;
   import flash.text.TextFieldType;
   import flash.text.TextFormat;
   import App;
   import net.wg.infrastructure.base.AbstractView;

   public class RazlomShopPanel extends AbstractView
   {
      public var onBuy:Function = null;
      public var onRefreshCatalog:Function = null;
      public var onClosePanel:Function = null;

      private var _bg:Sprite = null;
      private var _rootBox:Sprite = null;
      private var _rows:Sprite = null;
      private var _balance:TextField = null;
      private var _status:TextField = null;
      private var _lastData:Object = null;
      private var _counts:Object = {};

      private static var PANEL_W:int = 1040;
      private static var ROW_H:int = 54;
      private static var COL_BG:uint = 0x1B140D;
      private static var COL_ROW:uint = 0x2A2115;
      private static var COL_ROW_HL:uint = 0x3A2F1E;
      private static var COL_TEXT:uint = 0xE8DDC8;
      private static var COL_DIM:uint = 0x9B8D70;
      private static var COL_ACC:uint = 0xFFB64F;
      private static var COL_BTN:uint = 0x5A3D1E;
      private static var COL_BTN_HL:uint = 0x6F4C24;

      public function RazlomShopPanel()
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
         var px:Number = Math.max(4, Math.floor((sw - PANEL_W) / 2));
         var py:Number = Math.max(40, Math.floor((sh - 660) / 2) - 10);
         this._rootBox.x = px;
         this._rootBox.y = py;
         this._bg.x = 0;
         this._bg.y = 0;
         this._bg.width = sw;
         this._bg.height = sh;
      }

      private function mkText(parent:Sprite, x:int, y:int, w:int, size:int, color:uint, bold:Boolean = false) : TextField
      {
         var tf:TextField = new TextField();
         tf.x = x;
         tf.y = y;
         tf.width = w;
         tf.height = size + 8;
         tf.defaultTextFormat = new TextFormat("_sans", size, color, bold);
         tf.textColor = color;
         tf.selectable = false;
         tf.mouseEnabled = false;
         parent.addChild(tf);
         return tf;
      }

      private function mkButton(parent:Sprite, x:int, y:int, w:int, h:int, label:String, onClick:Function, bg:uint = 0) : Sprite
      {
         var btn:Sprite = new Sprite();
         btn.x = x;
         btn.y = y;
         var fill:uint = bg != 0 ? uint(bg) : uint(COL_BTN);
         btn.graphics.beginFill(fill);
         btn.graphics.lineStyle(1, 0x7A5230);
         btn.graphics.drawRoundRect(0, 0, w, h, 6, 6);
         btn.graphics.endFill();
         btn.buttonMode = true;
         btn.mouseChildren = false;
         var tf:TextField = new TextField();
         tf.width = w;
         tf.height = h;
         tf.defaultTextFormat = new TextFormat("_sans", 13, 0xFFD9A8, true);
         tf.text = label;
         tf.selectable = false;
         tf.mouseEnabled = false;
         tf.x = 0;
         tf.y = Math.floor((h - 16) / 2);
         btn.addChild(tf);
         btn.addEventListener(MouseEvent.CLICK, function(e:MouseEvent):void
         {
            onClick();
         });
         btn.addEventListener(MouseEvent.ROLL_OVER, function(e:MouseEvent):void
         {
            btn.graphics.clear();
            btn.graphics.beginFill(COL_BTN_HL);
            btn.graphics.lineStyle(1, 0x7A5230);
            btn.graphics.drawRoundRect(0, 0, w, h, 6, 6);
            btn.graphics.endFill();
         });
         btn.addEventListener(MouseEvent.ROLL_OUT, function(e:MouseEvent):void
         {
            btn.graphics.clear();
            btn.graphics.beginFill(fill);
            btn.graphics.lineStyle(1, 0x7A5230);
            btn.graphics.drawRoundRect(0, 0, w, h, 6, 6);
            btn.graphics.endFill();
         });
         parent.addChild(btn);
         return btn;
      }

      private function buildUi() : void
      {
         this._bg = new Sprite();
         this._bg.graphics.beginFill(0x000000, 0.45);
         this._bg.graphics.drawRect(0, 0, 10, 10);
         this._bg.graphics.endFill();
         this._bg.buttonMode = false;
         addChild(this._bg);

         this._rootBox = new Sprite();
         addChild(this._rootBox);
         this._rootBox.graphics.beginFill(COL_BG);
         this._rootBox.graphics.lineStyle(1, 0x7A5230);
         this._rootBox.graphics.drawRoundRect(0, 0, PANEL_W, 660, 10, 10);
         this._rootBox.graphics.endFill();

         this.mkText(this._rootBox, 20, 16, 640, 18, COL_ACC, true).text = "РАЗЛОМ: ЗАКУПКА С СЧЁТЧИКОМ";
         this._balance = this.mkText(this._rootBox, 380, 20, 480, 13, COL_ACC);
         this._balance.text = "";

         this.mkButton(this._rootBox, PANEL_W - 208, 14, 88, 30, "Обновить", this.doRefresh);
         this.mkButton(this._rootBox, PANEL_W - 112, 14, 92, 30, "Закрыть ✕", this.doClose);

         this._rows = new Sprite();
         this._rows.x = 0;
         this._rows.y = 56;
         this._rootBox.addChild(this._rows);

         this._status = this.mkText(this._rootBox, 20, 624, PANEL_W - 40, 12, COL_DIM);
         this._status.text = "Каталог загружается...";
      }

      private function doRefresh() : void
      {
         if(this.onRefreshCatalog != null)
         {
            this.onRefreshCatalog();
         }
      }

      private function doClose() : void
      {
         if(this.onClosePanel != null)
         {
            this.onClosePanel();
         }
      }

      private function clampCount(v:Object) : int
      {
         var n:int = parseInt(String(v));
         if(isNaN(n) || n < 1)
         {
            n = 1;
         }
         if(n > 20)
         {
            n = 20;
         }
         return n;
      }

      private function redrawList() : void
      {
         while(this._rows.numChildren > 0)
         {
            this._rows.removeChildAt(0);
         }
         this._counts = {};
         var data:Object = this._lastData;
         if(data == null)
         {
            return;
         }
         var balance:Object = data.balance || {};
         var parts:Array = [];
         for(var k:String in balance)
         {
            parts.push(k + ": " + balance[k]);
         }
         this._balance.text = parts.length > 0 ? "Баланс — " + parts.join("  |  ") : "";
         var products:Array = data.products || [];
         if(products.length == 0)
         {
            var emptyTf:TextField = this.mkText(this._rows, 24, 16, 900, 14, COL_DIM);
            emptyTf.text = "Нет товаров за монеты Разлома. Нажми «Обновить».";
            return;
         }
         var y:int = 8;
         for(var i:int = 0; i < products.length; i++)
         {
            var p:Object = products[i];
            var row:Sprite = new Sprite();
            row.x = 12;
            row.y = y;
            row.graphics.beginFill(COL_ROW);
            row.graphics.drawRoundRect(0, 0, PANEL_W - 24, ROW_H - 6, 6, 6);
            row.graphics.endFill();
            this._rows.addChild(row);

            var nameTf:TextField = this.mkText(row, 14, 8, 460, 14, COL_TEXT, true);
            nameTf.text = String(p.name);
            var metaTf:TextField = this.mkText(row, 14, 28, 460, 11, COL_DIM);
            metaTf.text = String(p.code);
            var priceTf:TextField = this.mkText(row, 496, 15, 130, 15, COL_ACC, true);
            priceTf.text = (p.price == null ? "?" : String(p.price)) + " " + String(p.currency).replace("razlom", "");

            var countLabel:TextField = this.mkText(row, 648, 15, 24, 13, COL_DIM);
            countLabel.text = "шт";
            var minus:Sprite = this.mkButton(row, 686, 8, 28, 32, "-", this.makeStep(p.code, -1), 0x241C10);
            var input:TextField = new TextField();
            input.x = 718;
            input.y = 8;
            input.width = 44;
            input.height = 32;
            input.defaultTextFormat = new TextFormat("_sans", 14, COL_TEXT, true);
            input.textColor = COL_TEXT;
            input.type = TextFieldType.INPUT;
            input.restrict = "0-9";
            input.maxChars = 2;
            input.border = true;
            input.borderColor = 0x7A5230;
            input.background = true;
            input.backgroundColor = 0x171310;
            input.text = "1";
            row.addChild(input);
            this._counts[String(p.code)] = input;
            var plus:Sprite = this.mkButton(row, 766, 8, 28, 32, "+", this.makeStep(p.code, 1), 0x241C10);

            var code:String = String(p.code);
            this.mkButton(row, 830, 8, 178, 32, "Купить", this.makeBuy(code, input));
            y = y + ROW_H;
         }
      }

      private function makeStep(code:String, delta:int) : Function
      {
         return function():void
         {
            var input:TextField = _counts[code] as TextField;
            if(input == null)
            {
               return;
            }
            var n:int = clampCount(input.text) + delta;
            if(n < 1)
            {
               n = 1;
            }
            if(n > 20)
            {
               n = 20;
            }
            input.text = String(n);
         };
      }

      private function makeBuy(code:String, input:TextField) : Function
      {
         return function():void
         {
            var n:int = clampCount(input.text);
            input.text = String(n);
            if(onBuy != null)
            {
               onBuy(code, n);
            }
         };
      }

      public function as_setData(data:Object) : void
      {
         this._lastData = data;
         if(data != null && data.status != null)
         {
            this._status.text = String(data.status);
         }
         this.redrawList();
      }

      override protected function onDispose() : void
      {
         this._lastData = null;
         this._counts = null;
         super.onDispose();
      }
   }
}
