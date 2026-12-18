package
{
   import flash.display.Sprite;
   import flash.display.DisplayObject;
   import flash.display.StageAlign;
   import flash.display.StageScaleMode;
   import flash.events.KeyboardEvent;
   import flash.events.Event;
   import flash.events.MouseEvent;
   import flash.geom.Point;
   import flash.geom.Rectangle;
   import flash.text.TextField;
   import flash.text.TextFieldType;
   import flash.text.TextFormat;
   import flash.ui.Keyboard;
   import flash.utils.Timer;
   import flash.events.TimerEvent;
   import App;
   import net.wg.infrastructure.base.AbstractView;

   public class SHPointsPanel extends AbstractView
   {
      public var onRefresh:Function = null;
      public var onSelectLineup:Function = null;
      public var onClosePanel:Function = null;
      public var onDebugPing:Function = null;
      public var onSelectSprint:Function = null;
      public var onSelectMerge:Function = null;
      public var onSplitLineup:Function = null;
      public var onRenameLineup:Function = null;
      public var onSetBattlesLimit:Function = null;
      public var onAssignGrid:Function = null;
      public var onBindCommander:Function = null;
      public var onUiState:Function = null;

      private var _bg:Sprite = null;
      private var _header:Sprite = null;
      private var _body:Sprite = null;
      private var _rootBox:Sprite = null;
      private var _menu:Sprite = null;
      private var _thumb:Sprite = null;

      private var _lastData:Object = null;
      private var _open:Object = {lineups:true, players:true, battles:true, clans:false, season:false, clan:false, matrix:false, rivals:false, history:false};
      private var _rivalFilter:String = null;
      private var _rivalDay:String = null;
      private var _lineupDay:String = null;
      private var _battleLimitText:String = null;
      private var _dSortKey:String = "fame";
      private var _dSortDir:int = -1;
      private var _mMode:String = "fame";
      private var _gmBSortKey:String = "time";
      private var _gmBSortDir:int = -1;
      private var _rivalTab:String = "clans";
      private var _rivalPage:int = 0;
      private var _rivalPageSize:int = 10;
      private var _rivalSortKey:String = "battles";
      private var _rivalSortDir:int = -1;
      private var _eSortKey:String = "elo";
      private var _eSortDir:int = 1;
      private var _gmTab:String = "overview";
      private var _mode:String = "sprints";
      private var _dragThumb:Boolean = false;
      private var _dragOffY:Number = 0;
      private var _modeBtnS:Sprite = null;
      private var _modeBtnG:Sprite = null;
      private var _tabsGm:Sprite = null;
      private var _gmTabBtns:Array = [];
      private var _gmTabNames:Array = [];
      private var _gmTabWidths:Array = [];
      private var _gmTabLabels:Array = [];
      private var _playerPage:int = 0;
      private var _playerPageSize:int = 10;
      private var _battlePage:int = 0;
      private var _battlePageSize:int = 10;
      private var _scrollY:Number = 0;
      private var _contentBottom:Number = 0;
      private var _sectionY:Object = {};
      private var _tabs:Sprite = null;
      private var _fresh:TextField = null;
      private var _timer:Timer = null;
      private var _sortKey:String = "fame";
      private var _sortDir:int = -1;

      private static var BODY_Y:int = 96;
      private static var BODY_H:int = 600;
      private var _info:TextField = null;

      private static var COL_BG:uint = 0x14161C;
      private static var COL_TEXT:uint = 0xDFE6F0;
      private static var COL_DIM:uint = 0x8B95A7;
      private static var COL_ACC:uint = 0x5AD1FF;
      private static var COL_POS:uint = 0x9FD894;
      private static var COL_NEG:uint = 0xFF8A80;
      private static var COL_HL:uint = 0x1D2B3A;

      // Роты ГК: буквы A-T и их названия (DIVISIONS из данных ГК)
      private static var ROTA_LETTERS:Array = ["A","B","C","D","E","F","G","H","I","J",
         "K","L","M","N","O","P","Q","R","S","T"];
      private static var ROTA_NAMES:Array = ["Альфа","Браво","Чарли","Дельта","Эхо","Фокстрот",
         "Гольф","Хотел","Индиа","Джульетт","Кило","Лима","Майк","Новембер","Оскар","Папа",
         "Квебек","Ромео","Сиерра","Танго"];

      public function SHPointsPanel()
      {
         super();
         visible = true;
         this.addEventListener(MouseEvent.MOUSE_DOWN, this.onSelfDown);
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
         var k:Number = Math.min(1, (sw - 24) / 1344, (sh - 90) / 704);
         if(k < 0.4)
         {
            k = 0.4;
         }
         this._rootBox.scaleX = k;
         this._rootBox.scaleY = k;
         var w:Number = 1344 * k;
         var h:Number = 704 * k;
         this._rootBox.x = Math.max(4, Math.floor((sw - w) / 2));
         this._rootBox.y = Math.max(30, Math.floor((sh - h) / 2) - 20);
      }

      private function fmt(n:Object, signed:Boolean = false) : String
      {
         if(n == null)
         {
            return "-";
         }
         var v:Number = Number(n);
         if(isNaN(v))
         {
            return "-";
         }
         var sign:String = "";
         if(v < 0)
         {
            sign = "-";
         }
         else if(signed && v > 0)
         {
            sign = "+";
         }
         var s:String = Math.abs(Math.round(v)).toString();
         var out:String = "";
         while(s.length > 3)
         {
            out = " " + s.substr(s.length - 3) + out;
            s = s.substr(0, s.length - 3);
         }
         return sign + s + out;
      }

      private function fmtDur(sec:Object) : String
      {
         if(sec == null)
         {
            return "-";
         }
         var s:int = int(Number(sec));
         return Math.floor(s / 60) + ":" + (s % 60 < 10 ? "0" : "") + (s % 60);
      }

      private function fmtDate(unix:Object) : String
      {
         // границы спринта - полуночи МСК: MSK-дата = UTC-поля (t + 3ч),
         // одинакова на любом часовом поясе (было: localtime - плыло)
         if(unix == null)
         {
            return "";
         }
         var d:Date = new Date((Number(unix) + 10800) * 1000);
         var dd:String = d.getUTCDate() < 10 ? "0" + d.getUTCDate() : "" + d.getUTCDate();
         var mm:String = d.getUTCMonth() + 1 < 10 ? "0" + (d.getUTCMonth() + 1) : "" + (d.getUTCMonth() + 1);
         return dd + "." + mm + "." + d.getUTCFullYear();
      }

      private function fmtTime(unix:Object) : String
      {
         if(unix == null)
         {
            return "";
         }
         var d:Date = new Date(Number(unix) * 1000);
         var dd:String = d.getDate() < 10 ? "0" + d.getDate() : "" + d.getDate();
         var mm:String = d.getMonth() + 1 < 10 ? "0" + (d.getMonth() + 1) : "" + (d.getMonth() + 1);
         var hh:String = d.getHours() < 10 ? "0" + d.getHours() : "" + d.getHours();
         var mi:String = d.getMinutes() < 10 ? "0" + d.getMinutes() : "" + d.getMinutes();
         return dd + "." + mm + " " + hh + ":" + mi;
      }

      private function fmtTimeMsk(unix:Object) : String
      {
         // время боя: combat_log кодирует московское время в epoch (tzone=3),
         // поэтому MSK-стена = UTC-поля значения; одинаково для любого пояса
         if(unix == null)
         {
            return "";
         }
         var d:Date = new Date(Number(unix) * 1000);
         var dd:String = d.getUTCDate() < 10 ? "0" + d.getUTCDate() : "" + d.getUTCDate();
         var mm:String = d.getUTCMonth() + 1 < 10 ? "0" + (d.getUTCMonth() + 1) : "" + (d.getUTCMonth() + 1);
         var hh:String = d.getUTCHours() < 10 ? "0" + d.getUTCHours() : "" + d.getUTCHours();
         var mi:String = d.getUTCMinutes() < 10 ? "0" + d.getUTCMinutes() : "" + d.getUTCMinutes();
         return dd + "." + mm + " " + hh + ":" + mi;
      }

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
         var bg:uint = active ? 0x1E4B6B : 0x173247;
         b.graphics.beginFill(bg);
         b.graphics.lineStyle(1, 0x2F6A94);
         b.graphics.drawRoundRect(0, 0, w, h, 6, 6);
         b.graphics.endFill();
         b.x = x;
         b.y = y;
         b.buttonMode = true;
         b.mouseChildren = false;
         var t:TextField = this.mkText(b, 0, Math.floor((h - 16) / 2), w, 12, 0xBFE3FF);
         var safeLabel:String = label;
         if(safeLabel == "<")
         {
            safeLabel = "&lt;";
         }
         else if(safeLabel == ">")
         {
            safeLabel = "&gt;";
         }
         t.htmlText = "<p align=\'center\'>" + safeLabel + "</p>";
         b.addEventListener(MouseEvent.CLICK, function(e:MouseEvent) : void
         {
            handler();
         });
         b.addEventListener(MouseEvent.ROLL_OVER, function(e:MouseEvent) : void
         {
            if(!active)
            {
               b.graphics.clear();
               b.graphics.beginFill(0x1E4B6B);
               b.graphics.lineStyle(1, 0x2F6A94);
               b.graphics.drawRoundRect(0, 0, w, h, 6, 6);
               b.graphics.endFill();
            }
         });
         b.addEventListener(MouseEvent.ROLL_OUT, function(e:MouseEvent) : void
         {
            if(!active)
            {
               b.graphics.clear();
               b.graphics.beginFill(0x173247);
               b.graphics.lineStyle(1, 0x2F6A94);
               b.graphics.drawRoundRect(0, 0, w, h, 6, 6);
               b.graphics.endFill();
            }
         });
         parent.addChild(b);
         return b;
      }

      private function buildUi() : void
      {
         this._rootBox = new Sprite();
         addChild(this._rootBox);

         this._bg = new Sprite();
         this._bg.graphics.beginFill(COL_BG);
         this._bg.graphics.lineStyle(2, 0x3D5A78);
         this._bg.graphics.drawRect(0, 0, 1344, 704);
         this._bg.graphics.endFill();
         this._rootBox.addChild(this._bg);

         this._header = new Sprite();
         this._header.graphics.beginFill(0x1A1E27);
         this._header.graphics.drawRect(0, 0, 1344, 34);
         this._header.graphics.endFill();
         this._rootBox.addChild(this._header);
         this._header.addEventListener(MouseEvent.MOUSE_DOWN, this.onHeaderDown);
         this._header.addEventListener(MouseEvent.MOUSE_UP, this.onHeaderUp);

         var title:TextField = this.mkText(this._header, 12, 7, 400, 15, COL_ACC, true);
         title.htmlText = "SH: Очки составов";

         this._fresh = this.mkText(this._header, 230, 9, 320, 12, 0xE57373);
         this._fresh.htmlText = "<p align='right'>обновлено: -</p>";
         this._timer = new Timer(1000);
         this._timer.addEventListener(TimerEvent.TIMER, this.onTimer);
         this._timer.start();

         this.mkButton(this._header, 1180, 5, 118, 24, "Обновить", this.doRefresh);
         this.mkButton(this._header, 1310, 5, 34, 24, "X", this.doClose);


         this._tabs = new Sprite();
         this._tabs.y = 34;
         this._rootBox.addChild(this._tabs);
         this.mkButton(this._tabs, 300, 4, 118, 18, "Составы", function() : void
         {
            gotoSection("lineups");
         });
         this.mkButton(this._tabs, 424, 4, 100, 18, "Матрица", function() : void
         {
            gotoSection("matrix");
         });
         this.mkButton(this._tabs, 530, 4, 100, 18, "Игроки", function() : void
         {
            gotoSection("players");
         });
         this.mkButton(this._tabs, 636, 4, 100, 18, "Бои", function() : void
         {
            gotoSection("battles");
         });
         this.mkButton(this._tabs, 742, 4, 108, 18, "Соперники", function() : void
         {
            gotoSection("rivals");
         });
         this.mkButton(this._tabs, 856, 4, 100, 18, "Кланы", function() : void
         {
            gotoSection("clans");
         });
         this.mkButton(this._tabs, 962, 4, 92, 18, "Сезон", function() : void
         {
            gotoSection("season");
         });
         this.mkButton(this._tabs, 1060, 4, 92, 18, "Клан", function() : void
         {
            gotoSection("clan");
         });
         this.mkButton(this._tabs, 1158, 4, 92, 18, "История", function() : void
         {
            gotoSection("history");
         });

         // переключатель режима: СПРИНТЫ / ГК (в шапке, сверху)
         this._modeBtnS = this.mkButton(this._header, 940, 5, 106, 24, "СПРИНТЫ", function() : void
         {
            setMode("sprints");
         }, true);
         this._modeBtnG = this.mkButton(this._header, 1052, 5, 76, 24, "ГК", function() : void
         {
            setMode("gm");
         }, false);

         // подвкладки режима ГК (видны только в режиме ГК)
         this._tabsGm = new Sprite();
         this._tabsGm.y = 34;
         this._tabsGm.visible = false;
         this._rootBox.addChild(this._tabsGm);
         var gmTabDefs:Array = [{k:"overview", t:"Обзор", w:110, x:300},
            {k:"provinces", t:"Провинции", w:130, x:418},
            {k:"battles", t:"Бои", w:80, x:556},
            {k:"grid", t:"Сетка", w:100, x:644},
            {k:"rotas", t:"Роты", w:90, x:752},
            {k:"players", t:"Игроки", w:100, x:850}];
         for(var gti:int = 0; gti < gmTabDefs.length; gti++)
         {
            var gt:Object = gmTabDefs[gti];
            var gbtn:Sprite = new Sprite();
            gbtn.name = "" + gti;
            gbtn.x = gt.x;
            gbtn.y = 4;
            gbtn.buttonMode = true;
            gbtn.mouseChildren = false;
            var gtLabel:TextField = this.mkText(gbtn, 0, 3, gt.w, 11, 0xBFE3FF);
            gtLabel.htmlText = "<p align='center'>" + gt.t + "</p>";
            this._gmTabBtns.push(gbtn);
            this._gmTabNames.push(gt.k);
            this._gmTabWidths.push(gt.w);
            this._gmTabLabels.push(gt.t);
            this._tabsGm.addChild(gbtn);
            this.refreshGmTabBtn(gti);
            (function(idx:int, w2:int, key2:String, b:Sprite) : void
            {
               b.addEventListener(MouseEvent.CLICK, function() : void
               {
                  setGmTab(key2);
               });
               b.addEventListener(MouseEvent.ROLL_OVER, function() : void
               {
                  refreshGmTabBtn(idx, true);
               });
               b.addEventListener(MouseEvent.ROLL_OUT, function() : void
               {
                  refreshGmTabBtn(idx, false);
               });
            })(gti, gt.w, gt.k, gbtn);
         }

         this._info = this.mkText(this._rootBox, 14, 62, 700, 13, COL_DIM);
         this._info.htmlText = "Данные загружаются...";

         this._body = new Sprite();
         this._body.y = BODY_Y;
         this._body.scrollRect = new Rectangle(0, 0, 1344, BODY_H);
         this._rootBox.addChild(this._body);

         var track:Sprite = new Sprite();
         track.graphics.beginFill(0x1C2029);
         track.graphics.drawRoundRect(0, 0, 6, BODY_H, 3, 3);
         track.graphics.endFill();
         track.x = 1334;
         track.y = BODY_Y;
         track.mouseEnabled = true;
         this._rootBox.addChild(track);
         this._thumb = new Sprite();
         this._thumb.graphics.beginFill(0x2F6A94);
         this._thumb.graphics.drawRoundRect(0, 0, 6, 120, 3, 3);
         this._thumb.graphics.endFill();
         this._thumb.x = 1334;
         this._thumb.y = BODY_Y;
         this._thumb.mouseEnabled = true;
         this._thumb.visible = false;
         this._rootBox.addChild(this._thumb);

         // интерактивная полоса: захват ползунка мышью + прыжок по клику на трек
         var strip:Sprite = new Sprite();
         strip.graphics.beginFill(0, 0);
         strip.graphics.drawRect(0, 0, 22, BODY_H);
         strip.graphics.endFill();
         strip.x = 1320;
         strip.y = BODY_Y;
         strip.buttonMode = true;
         this._rootBox.addChild(strip);
         var self2:SHPointsPanel = this;
         strip.addEventListener(MouseEvent.MOUSE_DOWN, function(e:MouseEvent) : void
         {
            var maxScroll:Number = Math.max(0, self2._contentBottom - BODY_H);
            if(maxScroll <= 0 || self2._thumb == null)
            {
               return;
            }
            var p:Point = self2._rootBox.globalToLocal(new Point(e.stageX, e.stageY));
            self2.startThumbDrag(p);
         });

         var info:TextField = this.mkText(this._body, 14, 12, 1100, 12, COL_DIM);
         info.htmlText = "Данные загружаются... ПКМ или «...» у состава — назначить «моим составом».";
      }

      private function doRefresh() : void
      {
         if(this.onRefresh != null)
         {
            this.onRefresh();
         }
      }

      private function doClose() : void
      {
         if(this.onClosePanel != null)
         {
            this.onClosePanel();
         }
      }

      private function onHeaderDown(e:MouseEvent) : void
      {
         this._rootBox.startDrag();
      }

      private function onHeaderUp(e:MouseEvent) : void
      {
         this._rootBox.stopDrag();
      }

      private function startThumbDrag(p:Point) : void
      {
         var maxScroll:Number = Math.max(0, this._contentBottom - BODY_H);
         if(maxScroll <= 0 || this._thumb == null)
         {
            return;
         }
         var th:Number = Math.max(30, Math.min(BODY_H, BODY_H * BODY_H / Math.max(1, this._contentBottom)));
         if(p.y < this._thumb.y || p.y > this._thumb.y + th)
         {
            // клик мимо ползунка: центрируем его на место клика
            this._thumb.y = Math.max(BODY_Y, Math.min(BODY_Y + BODY_H - th, p.y - th / 2));
         }
         this._dragThumb = true;
         this._thumb.startDrag(false, new Rectangle(1334, BODY_Y, 0, BODY_H - th));
         this.onDragFrame();
         this.addEventListener(Event.ENTER_FRAME, this.onDragFrame);
         if(this.stage != null)
         {
            this.stage.addEventListener(MouseEvent.MOUSE_UP, this.onThumbDragEnd);
         }
      }

      private function onSelfDown(e:MouseEvent) : void
      {
         if(parent != null && parent.numChildren > 1)
         {
            parent.setChildIndex(this, parent.numChildren - 1);
         }
         // фоллбэк перетаскивания ползунка: панель гарантированно ловит MOUSE_DOWN,
         // а прозрачная полоса в Scaleform может не проходить хит-тест
         try
         {
            if(this._rootBox != null && this._thumb != null)
            {
               var p:Point = this._rootBox.globalToLocal(new Point(e.stageX, e.stageY));
               if(p.x >= 1316 && p.x <= 1344 && p.y >= BODY_Y && p.y <= BODY_Y + BODY_H)
               {
                  this.startThumbDrag(p);
               }
            }
         }
         catch(err:Error)
         {
         }
      }

      private function onDragFrame(e:Event = null) : void
      {
         if(!this._dragThumb || this._thumb == null)
         {
            return;
         }
         var maxScroll:Number = Math.max(0, this._contentBottom - BODY_H);
         if(maxScroll <= 0)
         {
            return;
         }
         var th:Number = Math.max(30, Math.min(BODY_H, BODY_H * BODY_H / Math.max(1, this._contentBottom)));
         var ratio:Number = (this._thumb.y - BODY_Y) / Math.max(1, BODY_H - th);
         this._scrollY = Math.max(0, Math.min(maxScroll, ratio * maxScroll));
         this.applyScroll();
      }

      private function onThumbDragEnd(e:MouseEvent) : void
      {
         this._dragThumb = false;
         if(this._thumb != null)
         {
            this._thumb.stopDrag();
         }
         this.removeEventListener(Event.ENTER_FRAME, this.onDragFrame);
         var st:DisplayObject = e.currentTarget as DisplayObject;
         if(st != null)
         {
            st.removeEventListener(MouseEvent.MOUSE_UP, this.onThumbDragEnd);
         }
      }

      private function onWheel(e:MouseEvent) : void
      {
         var maxScroll:Number = Math.max(0, this._contentBottom - BODY_H);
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
            var maxScroll:Number = Math.max(1, this._contentBottom - BODY_H);
            var th:Number = Math.max(30, Math.min(BODY_H, BODY_H * BODY_H / this._contentBottom));
            var ty:Number = BODY_Y + (BODY_H - th) * (this._scrollY / maxScroll);
            this._thumb.y = ty;
            this._thumb.height = th;
            this._thumb.visible = maxScroll > 0;
         }
      }

      private function onTimer(e:TimerEvent) : void
      {
         if(this._fresh == null)
         {
            return;
         }
         if(this._lastData == null || this._lastData.generated_at == null || this._lastData.status == "loading")
         {
            this._fresh.htmlText = "<p align='right'>обновление...</p>";
            return;
         }
         var age:int = int((new Date()).time / 1000) - int(this._lastData != null ? this._lastData.generated_at : 0);
         var txt:String = "обновлено " + age + " сек назад";
         if(age > 600)
         {
            txt += " ( устарело )";
         }
         this._fresh.htmlText = "<p align='right'>" + txt + "</p>";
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

      private function drawMergeIcon(parent:Sprite, cx:Number, cy:Number, r:Number, color:uint) : void
      {
         // два перекрывающихся круга = объединённый состав
         var s:Sprite = new Sprite();
         s.graphics.beginFill(color, 0.3);
         s.graphics.drawCircle(cx - r * 0.55, cy, r * 0.8);
         s.graphics.endFill();
         s.graphics.beginFill(color, 0.3);
         s.graphics.drawCircle(cx + r * 0.55, cy, r * 0.8);
         s.graphics.endFill();
         s.graphics.lineStyle(1.5, color);
         s.graphics.drawCircle(cx - r * 0.55, cy, r * 0.8);
         s.graphics.drawCircle(cx + r * 0.55, cy, r * 0.8);
         s.graphics.lineStyle();
         parent.addChild(s);
      }

      private function drawCap(parent:Sprite, cx:Number, cy:Number, r:Number) : void
      {
         // военная фуражка: козырёк, золотая тулья, лента, кокарда
         var s:Sprite = new Sprite();
         s.graphics.beginFill(0x10141B);
         s.graphics.drawEllipse(cx - r * 1.1, cy - r * 0.3, r * 2.2, r * 0.65);
         s.graphics.endFill();
         s.graphics.beginFill(0xFFD700);
         s.graphics.moveTo(cx - r * 0.85, cy - r * 0.05);
         s.graphics.curveTo(cx - r * 0.85, cy - r * 1.5, cx, cy - r * 1.5);
         s.graphics.curveTo(cx + r * 0.85, cy - r * 1.5, cx + r * 0.85, cy - r * 0.05);
         s.graphics.lineTo(cx - r * 0.85, cy - r * 0.05);
         s.graphics.endFill();
         s.graphics.beginFill(0xB8860B);
         s.graphics.drawRect(cx - r * 0.85, cy - r * 0.5, r * 1.7, r * 0.45);
         s.graphics.endFill();
         s.graphics.beginFill(0xFFFFFF);
         s.graphics.drawCircle(cx, cy - r, r * 0.3);
         s.graphics.endFill();
         parent.addChild(s);
      }

      private function hideMenu() : void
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
      }

      private var _backdrop:Sprite = null;

      private function lineupMembers(name:String) : int
      {
         var n:int = 1;
         var lineups:Object = this._lastData != null && this._lastData.lineups != null ? this._lastData.lineups : [];
         for(var i:int = 0; i < lineups.length; i++)
         {
            if(lineups[i].name == name && lineups[i].members != null)
            {
               n = lineups[i].members.length;
               break;
            }
         }
         return n;
      }

      private function lineupGrouped(name:String) : Boolean
      {
         var lineups:Object = this._lastData != null && this._lastData.lineups != null ? this._lastData.lineups : [];
         for(var i:int = 0; i < lineups.length; i++)
         {
            if(lineups[i].name == name)
            {
               return lineups[i].grouped == true;
            }
         }
         return false;
      }

      private function menuBackdrop() : void
      {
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
      }

      private function menuItem(menu:Sprite, y:int, label:String, handler:Function, mw:int = 296) : void
      {
         var row:Sprite = new Sprite();
         row.graphics.beginFill(0, 0);
         row.graphics.drawRect(0, 0, mw, 22);
         row.graphics.endFill();
         row.y = y;
         row.buttonMode = true;
         row.mouseChildren = false;
         var t:TextField = this.mkText(row, 10, 4, mw - 16, 12, 0xBFE3FF);
         t.htmlText = label;
         row.addEventListener(MouseEvent.ROLL_OVER, function(e:MouseEvent) : void
         {
            row.graphics.clear();
            row.graphics.beginFill(0x1E4B6B);
            row.graphics.drawRect(0, 0, mw, 22);
            row.graphics.endFill();
         });
         row.addEventListener(MouseEvent.ROLL_OUT, function(e:MouseEvent) : void
         {
            row.graphics.clear();
            row.graphics.beginFill(0, 0);
            row.graphics.drawRect(0, 0, mw, 22);
            row.graphics.endFill();
         });
         row.addEventListener(MouseEvent.CLICK, function(e:MouseEvent) : void
         {
            handler();
         });
         menu.addChild(row);
      }

      private function showMenuList(name:String, sx:Number, sy:Number, chooser:Boolean) : void
      {
         this.hideMenu();
         this.menuBackdrop();
         var menu:Sprite = new Sprite();
         var canSplit:Boolean = this.lineupMembers(name) > 1 || this.lineupGrouped(name);
         var rows:int = chooser ? 0 : (canSplit ? 4 : 3);
         if(chooser)
         {
            var lineups:Object = this._lastData != null && this._lastData.lineups != null ? this._lastData.lineups : [];
            for(var i:int = 0; i < lineups.length; i++)
            {
               if(lineups[i].name != name)
               {
                  rows++;
               }
            }
         }
         var h:int = 30 + rows * 24 + 8;
         menu.graphics.beginFill(0x1C2029);
         menu.graphics.lineStyle(1, 0x2F6A94);
         menu.graphics.drawRoundRect(0, 0, 312, h, 6, 6);
         menu.graphics.endFill();
         menu.x = Math.min(Math.max(4, sx), 1344 - 320);
         // sy - координата внутри прокручиваемого контента: переводим в видимую область
         menu.y = BODY_Y + Math.max(4, Math.min(sy - this._scrollY, BODY_H - h - 6));
         var title:TextField = this.mkText(menu, 10, 6, 292, 12, COL_ACC, true);
         title.htmlText = chooser ? ("Объединить: " + name + " + ...") : name;
         if(!chooser)
         {
            this.menuItem(menu, 30, "Назначить моим составом", function() : void
            {
               if(onSelectLineup != null)
               {
                  onSelectLineup(name);
               }
               hideMenu();
            });
            this.menuItem(menu, 54, "Объединить с другим составом...", function() : void
            {
               hideMenu();
               showMenuList(name, sx, sy, true);
            });
            if(canSplit)
            {
               this.menuItem(menu, 78, "Разъединить состав", function() : void
               {
                  if(onSplitLineup != null)
                  {
                     onSplitLineup(name);
                  }
                  hideMenu();
               });
            }
            this.menuItem(menu, canSplit ? 102 : 78, "Задать название команды...", function() : void
            {
               hideMenu();
               showRenameBox(name, sx, sy);
            });
         }
         else
         {
            var lineups:Object = this._lastData != null && this._lastData.lineups != null ? this._lastData.lineups : [];
            var yy:int = 30;
            for(var j:int = 0; j < lineups.length; j++)
            {
               var other:String = lineups[j].name;
               if(other == name)
               {
                  continue;
               }
               var otherName:String = other;
               this.menuItem(menu, yy, "+ " + other, function(o:String) : Function
               {
                  return function() : void
                  {
                     if(onSelectMerge != null)
                     {
                        onSelectMerge(name, o);
                     }
                     hideMenu();
                  };
               }(otherName));
               yy += 24;
            }
         }
         this._menu = menu;
         this._rootBox.addChild(menu);
      }

      private function rowClick(name:String, sx:Number, sy:Number) : void
      {
         this.showMenuList(name, sx, sy, false);
      }

      private function showRenameBox(name:String, sx:Number, sy:Number) : void
      {
         this.hideMenu();
         this.menuBackdrop();
         var menu:Sprite = new Sprite();
         menu.graphics.beginFill(0x1C2029);
         menu.graphics.lineStyle(1, 0x2F6A94);
         menu.graphics.drawRoundRect(0, 0, 312, 96, 6, 6);
         menu.graphics.endFill();
         menu.x = Math.min(Math.max(4, sx), 1344 - 320);
         // sy - координата внутри прокручиваемого контента: переводим в видимую область
         menu.y = BODY_Y + Math.max(4, Math.min(sy - this._scrollY, BODY_H - 104));
         var title:TextField = this.mkText(menu, 10, 6, 292, 12, COL_ACC, true);
         title.htmlText = "Название команды";
         var input:TextField = new TextField();
         input.x = 10;
         input.y = 26;
         input.width = 292;
         input.height = 22;
         input.type = TextFieldType.INPUT;
         input.border = true;
         input.background = true;
         input.backgroundColor = 0x10141B;
         input.borderColor = 0x2F6A94;
         input.selectable = true;
         input.mouseEnabled = true;
         input.doubleClickEnabled = true;
         input.maxChars = 48;
         input.defaultTextFormat = new TextFormat("_sans", 12, COL_TEXT);
         input.text = name;
         menu.addChild(input);
         var self:SHPointsPanel = this;

         var confirm:Function = function() : void
         {
            var newName:String = input.text != null ? input.text.replace(/^\s+|\s+$/g, "") : "";
            if(self.onRenameLineup != null && newName.length > 0)
            {
               self.onRenameLineup(name, newName);
            }
            self.hideMenu();
         };
         input.addEventListener(KeyboardEvent.KEY_DOWN, function(e:KeyboardEvent) : void
         {
            if(e.keyCode == Keyboard.ENTER)
            {
               confirm();
            }
         });
         this.mkButton(menu, 10, 60, 140, 26, "Сохранить", confirm);
         this.mkButton(menu, 162, 60, 140, 26, "Отмена", function() : void
         {
            self.hideMenu();
         });
         this._menu = menu;
         this._rootBox.addChild(menu);
         try
         {
            if(input.stage != null)
            {
               input.stage.focus = input;
               input.setSelection(0, input.text.length);
            }
         }
         catch(e:Error)
         {
         }
      }

      private function gotoSection(key:String) : void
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

      private function addRowHoverHandlers(r:Sprite, w:int, h:int, y:int) : void
      {
         var draw:Function = function(color:uint, alpha:Number) : void
         {
            r.graphics.clear();
            r.graphics.beginFill(color, alpha);
            r.graphics.drawRect(6, y - 2, w, h);
            r.graphics.endFill();
         };
         r.addEventListener(MouseEvent.ROLL_OVER, function(e:MouseEvent) : void
         {
            draw(0x2A3344, 1);
         });
         r.addEventListener(MouseEvent.ROLL_OUT, function(e:MouseEvent) : void
         {
            draw(0, 0);
         });
      }

      private function addHoverStrip(parent:Sprite, x:int, y:int, w:int, h:int) : Sprite
      {
         var r:Sprite = new Sprite();
         r.graphics.beginFill(0, 0);
         r.graphics.drawRect(0, 0, w, h);
         r.graphics.endFill();
         r.x = x;
         r.y = y;
         r.addEventListener(MouseEvent.ROLL_OVER, function(e:MouseEvent) : void
         {
            r.graphics.clear();
            r.graphics.beginFill(0x2A3344);
            r.graphics.drawRect(0, 0, w, h);
            r.graphics.endFill();
         });
         r.addEventListener(MouseEvent.ROLL_OUT, function(e:MouseEvent) : void
         {
            r.graphics.clear();
            r.graphics.beginFill(0, 0);
            r.graphics.drawRect(0, 0, w, h);
            r.graphics.endFill();
         });
         parent.addChild(r);
         return r;
      }

      private function rivalMatch(row:Object, data:Object, filter:String) : Boolean
      {
         if(filter == null)
         {
            return true;
         }
         var lineups:Object = data.lineups != null ? data.lineups : [];
         for(var i:int = 0; i < lineups.length; i++)
         {
            if(lineups[i].name == filter && lineups[i].members != null)
            {
               return row.commander == filter || lineups[i].members.indexOf(row.commander) >= 0;
            }
         }
         return true;
      }

      private function setRivalFilter(filter:String) : void
      {
         _rivalFilter = filter;
         _rivalPage = 0;
         if(_lastData != null)
         {
            _keepScroll = true;
            renderAll(_lastData);
         }
      }

      private function setRivalTab(tab:String) : void
      {
         _rivalTab = tab;
         _rivalPage = 0;
         if(_lastData != null)
         {
            _keepScroll = true;
            renderAll(_lastData);
         }
      }

      private function makeRivalSortHandler(k:String) : Function
      {
         var self:SHPointsPanel = this;
         return function(e:MouseEvent) : void
         {
            if(self._rivalSortKey == k)
            {
               self._rivalSortDir = -self._rivalSortDir;
            }
            else
            {
               self._rivalSortKey = k;
               self._rivalSortDir = k == "name" ? 1 : -1;
            }
            self._rivalPage = 0;
            if(self._lastData != null)
            {
               self._keepScroll = true;
               self.renderAll(self._lastData);
            }
         };
      }

      private function makeRivalSizeHandler(sz:int) : Function
      {
         var self:SHPointsPanel = this;
         return function() : void
         {
            self._rivalPageSize = sz;
            self._rivalPage = 0;
            if(self._lastData != null)
            {
               self.renderAll(self._lastData);
            }
         };
      }

      private function makeEloSortHandler(k:String) : Function
      {
         var self:SHPointsPanel = this;
         return function(e:MouseEvent) : void
         {
            if(self._eSortKey == k)
            {
               self._eSortDir = -self._eSortDir;
            }
            else
            {
               self._eSortKey = k;
               self._eSortDir = k == "elo" ? 1 : -1;
            }
            if(self._lastData != null)
            {
               self._keepScroll = true;
               self.renderAll(self._lastData);
            }
         };
      }

      private function makeDaySortHandler(k:String) : Function
      {
         var self:SHPointsPanel = this;
         return function(e:MouseEvent) : void
         {
            if(self._dSortKey == k)
            {
               self._dSortDir = -self._dSortDir;
            }
            else
            {
               self._dSortKey = k;
               self._dSortDir = -1;
            }
            if(self._lastData != null)
            {
               self._keepScroll = true;
               self.renderAll(self._lastData);
            }
         };
      }

      private function dayKeyOf(t:Object) : String
      {
         // зеркало python _primeKey: combat-время несёт МСК в UTC-полях,
         // ключ от utc(t - 3ч) - одинаково на любом ПК (бои после полуночи
         // относятся к прайму предыдущего вечера)
         if(t == null)
         {
            return "";
         }
         var d:Date = new Date((Number(t) - 10800) * 1000);
         var mm:String = d.getUTCMonth() + 1 < 10 ? "0" + (d.getUTCMonth() + 1) : "" + (d.getUTCMonth() + 1);
         var dd:String = d.getUTCDate() < 10 ? "0" + d.getUTCDate() : "" + d.getUTCDate();
         return mm + "-" + dd;
      }

      private function dayVal(ds:Object, k:String) : Number
      {
         if(ds == null)
         {
            return -1e9;
         }
         if(k == "battles")
         {
            return Number(ds.battles);
         }
         if(k == "wins")
         {
            return Number(ds.wins);
         }
         if(k == "loss")
         {
            return Number(ds.losses);
         }
         if(k == "winrate")
         {
            return Number(ds.battles) > 0 ? 100.0 * Number(ds.wins) / Number(ds.battles) : -1;
         }
         if(k == "fame")
         {
            return Number(ds.fame);
         }
         return -1e9;
      }

      private function dayLabelText(data:Object, day:String, allLabel:String) : String
      {
         if(day == null || day == "")
         {
            return "День: " + allLabel;
         }
         var keys:Object = data.keys != null ? data.keys : [];
         for(var i:int = 0; i < keys.length; i++)
         {
            if(keys[i].key == day && keys[i].label != null)
            {
               return "День: " + keys[i].label;
            }
         }
         return "День: " + day;
      }

      private function setMatrixMode(mode:String) : void
      {
         _mMode = mode;
         if(_lastData != null)
         {
            _keepScroll = true;
            renderAll(_lastData);
         }
      }

      private function makeGmBattleSortHandler(k:String) : Function
      {
         var self:SHPointsPanel = this;
         return function(e:MouseEvent) : void
         {
            if(self._gmBSortKey == k)
            {
               self._gmBSortDir = -self._gmBSortDir;
            }
            else
            {
               self._gmBSortKey = k;
               self._gmBSortDir = -1;
            }
            if(self._lastData != null)
            {
               self._keepScroll = true;
               self.renderAll(self._lastData);
            }
         };
      }

      private function gmProvKey(pid:String) : String
      {
         var s:String = pid != null ? pid.toLowerCase() : "";
         s = s.replace(/^\s+|\s+$/g, "");
         if(s.indexOf("province_") == 0)
         {
            s = s.substr(9);
         }
         return s;
      }

      private function gmRotaName(letter:String) : String
      {
         var lt:String = letter != null ? String(letter).toUpperCase() : "";
         var gm:Object = this._lastData != null && this._lastData.gm != null ? this._lastData.gm : {};
         var rotas:Object = gm.rotas != null ? gm.rotas : [];
         for(var i:int = 0; i < rotas.length; i++)
         {
            if(rotas[i] != null && rotas[i].letter == lt && rotas[i].name != null)
            {
               return "" + rotas[i].name;
            }
         }
         var idx:int = ROTA_LETTERS.indexOf(lt);
         return idx >= 0 && idx < ROTA_NAMES.length ? "" + ROTA_NAMES[idx] : "";
      }

      private function gmRotaCommander(letter:String) : String
      {
         var lt:String = letter != null ? String(letter).toUpperCase() : "";
         if(lt == "")
         {
            return "";
         }
         var gm:Object = this._lastData != null && this._lastData.gm != null ? this._lastData.gm : {};
         var cmds:Object = gm.commanders != null ? gm.commanders : {};
         if(cmds[lt] != null && String(cmds[lt]) != "")
         {
            return "" + cmds[lt];
         }
         var rotas:Object = gm.rotas != null ? gm.rotas : [];
         for(var i:int = 0; i < rotas.length; i++)
         {
            if(rotas[i] != null && rotas[i].letter == lt && rotas[i].commander != null && String(rotas[i].commander) != "")
            {
               return "" + rotas[i].commander;
            }
         }
         return "";
      }

      private function gmCandidateList(data:Object) : Array
      {
         var out:Array = [];
         var seen:Object = {};
         var gm:Object = data != null && data.gm != null ? data.gm : {};
         var add:Function = function(n:Object) : void
         {
            if(n == null)
            {
               return;
            }
            var s:String = String(n).replace(/^\s+|\s+$/g, "");
            if(s.length == 0 || s.length > 64)
            {
               return;
            }
            var lk:String = s.toLowerCase();
            if(seen[lk] != null)
            {
               return;
            }
            seen[lk] = true;
            out.push(s);
         };
         var cand:Object = gm.candidates != null ? gm.candidates : [];
         for(var ci:int = 0; ci < cand.length; ci++)
         {
            add(cand[ci]);
         }
         var roster:Object = gm.roster != null ? gm.roster : [];
         for(var ri:int = 0; ri < roster.length; ri++)
         {
            if(roster[ri] != null)
            {
               add(roster[ri].nickname);
            }
         }
         var players:Object = data != null && data.players != null ? data.players : [];
         for(var pi:int = 0; pi < players.length; pi++)
         {
            if(players[pi] != null)
            {
               add(players[pi].nickname);
            }
         }
         var cmds:Object = gm.commanders != null ? gm.commanders : {};
         for(var k:String in cmds)
         {
            add(cmds[k]);
         }
         var rotas:Object = gm.rotas != null ? gm.rotas : [];
         for(var tj:int = 0; tj < rotas.length; tj++)
         {
            if(rotas[tj] != null)
            {
               add(rotas[tj].commander);
            }
         }
         out.sort(function(a:String, b:String) : int
         {
            var al:String = a.toLowerCase();
            var bl:String = b.toLowerCase();
            if(al < bl)
            {
               return -1;
            }
            if(al > bl)
            {
               return 1;
            }
            return 0;
         });
         return out;
      }

      private function makeGridBtnHandler(provinceKey:String, sy:Number) : Function
      {
         var self:SHPointsPanel = this;
         return function() : void
         {
            self.showGridMenu(provinceKey, 900, sy);
         };
      }

      private function makeRotaBindBtnHandler(letter:String, sy:Number) : Function
      {
         var self:SHPointsPanel = this;
         return function() : void
         {
            self.showCommanderMenu(letter, 940, sy);
         };
      }

      private function showGridMenu(provinceKey:String, sx:Number, sy:Number) : void
      {
         // выпадающий список рот A-T для провинции («сетка боёв прайма»)
         var self:SHPointsPanel = this;
         this.hideMenu();
         this.menuBackdrop();
         var menuW:int = 360;
         var rowH:int = 22;
         var rows:int = ROTA_LETTERS.length + 1;
         var h:int = 30 + rows * rowH + 8;
         var menu:Sprite = new Sprite();
         menu.graphics.beginFill(0x1C2029);
         menu.graphics.lineStyle(1, 0x2F6A94);
         menu.graphics.drawRoundRect(0, 0, menuW, h, 6, 6);
         menu.graphics.endFill();
         menu.x = Math.min(Math.max(4, sx), 1344 - menuW - 8);
         menu.y = BODY_Y + Math.max(4, Math.min(sy - this._scrollY, BODY_H - h - 6));
         var gm:Object = this._lastData != null && this._lastData.gm != null ? this._lastData.gm : {};
         var gridMap:Object = gm.grid != null ? gm.grid : {};
         var cur:String = gridMap[provinceKey] != null ? String(gridMap[provinceKey]).toUpperCase() : "";
         var title:TextField = this.mkText(menu, 10, 6, menuW - 20, 12, COL_ACC, true);
         title.htmlText = "Рота на провинцию";
         var y2:int = 30;
         this.menuItem(menu, y2, (cur == "" ? ">> " : "") + "— не назначена", function() : void
         {
            self.hideMenu();
            if(self.onAssignGrid != null)
            {
               self.onAssignGrid(provinceKey, "");
            }
         }, menuW - 16);
         y2 += rowH;
         for(var i:int = 0; i < ROTA_LETTERS.length; i++)
         {
            var letter:String = "" + ROTA_LETTERS[i];
            var rname:String = this.gmRotaName(letter);
            var rcmd:String = this.gmRotaCommander(letter);
            var lbl:String = (cur == letter ? ">> " : "") + letter + " · " + rname + (rcmd != "" ? " — " + rcmd : " (свободна)");
            this.menuItem(menu, y2, lbl, function(lt:String) : Function
            {
               return function() : void
               {
                  self.hideMenu();
                  if(self.onAssignGrid != null)
                  {
                     self.onAssignGrid(provinceKey, lt);
                  }
               };
            }(letter), menuW - 16);
            y2 += rowH;
         }
         this._menu = menu;
         this._rootBox.addChild(menu);
      }

      private function showCommanderMenu(letter:String, sx:Number, sy:Number) : void
      {
         // выпадающий список с поиском по нику: привязка командира к букве роты
         var self:SHPointsPanel = this;
         this.hideMenu();
         this.menuBackdrop();
         var menuW:int = 380;
         var menuH:int = 368;
         var rowH:int = 22;
         var maxRows:int = 11;
         var listH:int = maxRows * rowH;
         var cur:String = this.gmRotaCommander(letter);
         var rname:String = this.gmRotaName(letter);
         var allNames:Array = this.gmCandidateList(this._lastData);
         var menu:Sprite = new Sprite();
         menu.graphics.beginFill(0x1C2029);
         menu.graphics.lineStyle(1, 0x2F6A94);
         menu.graphics.drawRoundRect(0, 0, menuW, menuH, 6, 6);
         menu.graphics.endFill();
         menu.x = Math.min(Math.max(4, sx), 1344 - menuW - 8);
         menu.y = BODY_Y + Math.max(4, Math.min(sy - this._scrollY, BODY_H - menuH - 6));
         var title:TextField = this.mkText(menu, 10, 6, menuW - 20, 12, COL_ACC, true);
         title.htmlText = "Рота " + letter + (rname != "" ? " · " + rname : "");
         var curLbl:TextField = this.mkText(menu, 10, 23, menuW - 20, 11, COL_DIM);
         curLbl.htmlText = "Командир сейчас: " + (cur != "" ? cur : "не привязан");
         var input:TextField = new TextField();
         input.x = 10;
         input.y = 43;
         input.width = menuW - 20;
         input.height = 22;
         input.type = TextFieldType.INPUT;
         input.border = true;
         input.background = true;
         input.backgroundColor = 0x10141B;
         input.borderColor = 0x2F6A94;
         input.selectable = true;
         input.mouseEnabled = true;
         input.doubleClickEnabled = true;
         input.maxChars = 32;
         input.defaultTextFormat = new TextFormat("_sans", 12, COL_TEXT);
         menu.addChild(input);
         var countLbl:TextField = this.mkText(menu, 10, 68, menuW - 20, 10, COL_DIM);
         var list:Sprite = new Sprite();
         list.x = 6;
         list.y = 84;
         list.scrollRect = new Rectangle(0, 0, menuW - 12, listH);
         menu.addChild(list);
         var state:Object = {query:"", offset:0, matches:[]};
         var submit:Function = function(nm:String) : void
         {
            self.hideMenu();
            if(self.onBindCommander != null)
            {
               self.onBindCommander(letter, nm);
            }
         };
         var addRow:Function = function(nm:String, idx:int) : void
         {
            var row:Sprite = new Sprite();
            row.graphics.beginFill(0, 0);
            row.graphics.drawRect(0, 0, menuW - 12, rowH);
            row.graphics.endFill();
            row.y = idx * rowH;
            row.buttonMode = true;
            row.mouseChildren = false;
            var t:TextField = self.mkText(row, 8, 4, menuW - 36, 12, nm == cur ? COL_POS : COL_TEXT);
            t.htmlText = (nm == cur ? "★ " : "") + nm;
            row.addEventListener(MouseEvent.ROLL_OVER, function(e:MouseEvent) : void
            {
               row.graphics.clear();
               row.graphics.beginFill(0x1E4B6B);
               row.graphics.drawRect(0, 0, menuW - 12, rowH);
               row.graphics.endFill();
            });
            row.addEventListener(MouseEvent.ROLL_OUT, function(e:MouseEvent) : void
            {
               row.graphics.clear();
               row.graphics.beginFill(0, 0);
               row.graphics.drawRect(0, 0, menuW - 12, rowH);
               row.graphics.endFill();
            });
            row.addEventListener(MouseEvent.CLICK, function(e:MouseEvent) : void
            {
               submit(nm);
            });
            list.addChild(row);
         };
         var renderList:Function = function() : void
         {
            while(list.numChildren > 0)
            {
               list.removeChildAt(0);
            }
            var q:String = state.query != null ? String(state.query).toLowerCase() : "";
            var matches:Array = [];
            for(var i:int = 0; i < allNames.length; i++)
            {
               var nm:String = "" + allNames[i];
               if(q == "" || nm.toLowerCase().indexOf(q) >= 0)
               {
                  matches.push(nm);
               }
            }
            state.matches = matches;
            var maxOff:int = Math.max(0, matches.length - maxRows);
            if(int(state.offset) > maxOff)
            {
               state.offset = maxOff;
            }
            if(int(state.offset) < 0)
            {
               state.offset = 0;
            }
            var off:int = int(state.offset);
            countLbl.htmlText = (q == "" ? "Игроков: " + matches.length : "Найдено: " + matches.length) +
               (matches.length > maxRows ? "  ·  колесо мыши — прокрутка" : "");
            var shown:int = Math.min(maxRows, matches.length - off);
            for(var j:int = 0; j < shown; j++)
            {
               addRow(matches[off + j], j);
            }
            if(matches.length == 0)
            {
               var none:TextField = self.mkText(list, 8, 4, menuW - 32, 12, COL_DIM);
               none.htmlText = "Ник не найден";
            }
         };
         input.addEventListener(Event.CHANGE, function(e:Event) : void
         {
            state.query = input.text != null ? input.text : "";
            state.offset = 0;
            renderList();
         });
         input.addEventListener(KeyboardEvent.KEY_DOWN, function(e:KeyboardEvent) : void
         {
            if(e.keyCode == Keyboard.ENTER)
            {
               var m:Array = state.matches;
               var o:int = int(state.offset);
               if(m != null && o >= 0 && o < m.length)
               {
                  submit("" + m[o]);
               }
            }
            else if(e.keyCode == Keyboard.ESCAPE)
            {
               self.hideMenu();
            }
         });
         list.addEventListener(MouseEvent.MOUSE_WHEEL, function(e:MouseEvent) : void
         {
            e.stopPropagation();
            state.offset = int(state.offset) + (e.delta < 0 ? 2 : -2);
            renderList();
         });
         menu.addEventListener(MouseEvent.MOUSE_WHEEL, function(e:MouseEvent) : void
         {
            e.stopPropagation();
         });
         this.mkButton(menu, 10, 334, 170, 26, "Отвязать командира", function() : void
         {
            self.hideMenu();
            if(self.onBindCommander != null)
            {
               self.onBindCommander(letter, "");
            }
         });
         this.mkButton(menu, menuW - 110, 334, 100, 26, "Закрыть", function() : void
         {
            self.hideMenu();
         });
         this._menu = menu;
         this._rootBox.addChild(menu);
         renderList();
         try
         {
            if(input.stage != null)
            {
               input.stage.focus = input;
            }
         }
         catch(e:Error)
         {
         }
      }

      private function makeGmBattleComparator() : Function
      {
         var self:SHPointsPanel = this;
         return function(a:Object, b:Object) : int
         {
            var k:String = self._gmBSortKey;
            if(k == "commander" || k == "enemy" || k == "map" || k == "result" || k == "front" || k == "province" || k == "rota")
            {
               return String(a[k] != null ? a[k] : "").localeCompare(String(b[k] != null ? b[k] : "")) * self._gmBSortDir;
            }
            var av:Number = a[k] != null ? Number(a[k]) : -1e9;
            var bv:Number = b[k] != null ? Number(b[k]) : -1e9;
            if(isNaN(av))
            {
               av = -1e9;
            }
            if(isNaN(bv))
            {
               bv = -1e9;
            }
            return (av - bv) * self._gmBSortDir;
         };
      }

      private function lineupAvgElo(rawB:Object, eloMap:Object, name:String, dayKey:String) : Object
      {
         // средний ЭЛО соперников: name == null - по всем боям (итого за день);
         // dayKey == null - за весь спринт. Вернёт null, если ЭЛО ещё не загружен.
         var sum:Number = 0;
         var cnt:int = 0;
         for(var i:int = 0; i < rawB.length; i++)
         {
            var rb:Object = rawB[i];
            if(name != null && rb.commander != name)
            {
               continue;
            }
            if(dayKey != null && dayKey != "" && this.dayKeyOf(rb.time) != dayKey)
            {
               continue;
            }
            var eV:Number = rb.enemy_id != null && eloMap[rb.enemy_id] != null ? Number(eloMap[rb.enemy_id]) : NaN;
            if(!isNaN(eV))
            {
               sum += eV;
               cnt++;
            }
         }
         return cnt > 0 ? Math.round(sum / cnt) : null;
      }

      private function makeBattleLimitPresetHandler(n:int) : Function
      {
         var self:SHPointsPanel = this;
         return function() : void
         {
            self._battleLimitText = "" + n;
            if(self.onSetBattlesLimit != null)
            {
               self.onSetBattlesLimit(n);
            }
         };
      }

      private function rivalRowMatch(row:Object, data:Object) : Boolean
      {
         // фильтр Соперников: состав (кнопки) + выбранный день
         if(!this.rivalMatch(row, data, _rivalFilter))
         {
            return false;
         }
         if(_rivalDay != null && _rivalDay != "" && this.dayKeyOf(row.time) != _rivalDay)
         {
            return false;
         }
         return true;
      }

      private function makeDayBtnHandler(sx:Number, sy:Number, allLabel:String, forLineups:Boolean) : Function
      {
         var self:SHPointsPanel = this;
         return function() : void
         {
            self.showDayMenu(sx, sy, forLineups ? self._lineupDay : self._rivalDay, allLabel, forLineups);
         };
      }

      private function applyBattleLimit() : void
      {
         var txt:String = this._battleLimitText != null ? this._battleLimitText : "";
         if(txt.length == 0)
         {
            return;
         }
         var n:int = parseInt(txt, 10);
         if(isNaN(n) || n < 1)
         {
            return;
         }
         if(this.onSetBattlesLimit != null)
         {
            this.onSetBattlesLimit(n);
         }
      }

      private function showDayMenu(sx:Number, sy:Number, current:String, allLabel:String, forLineups:Boolean) : void
      {
         var self:SHPointsPanel = this;
         this.hideMenu();
         this.menuBackdrop();
         var menu:Sprite = new Sprite();
         var keys:Object = this._lastData != null && this._lastData.keys != null ? this._lastData.keys : [];
         var rows:int = keys.length + 1;
         var h:int = 30 + rows * 24 + 8;
         menu.graphics.beginFill(0x1C2029);
         menu.graphics.lineStyle(1, 0x2F6A94);
         menu.graphics.drawRoundRect(0, 0, 312, h, 6, 6);
         menu.graphics.endFill();
         menu.x = Math.min(Math.max(4, sx), 1344 - 320);
         // sy - координата ВНУТРИ прокручиваемого контента: сначала переводим
         // в видимую область (минус скролл), потом зажимаем в границы тела
         menu.y = BODY_Y + Math.max(4, Math.min(sy - this._scrollY, BODY_H - h - 6));
         var title:TextField = this.mkText(menu, 10, 6, 292, 12, COL_ACC, true);
         title.htmlText = "Статистика за день";
         var y2:int = 30;
         var allTxt:String = (current == null || current == "") ? ">> " + allLabel : allLabel;
         this.menuItem(menu, y2, allTxt, function() : void
         {
            if(forLineups)
            {
               self._lineupDay = null;
               self._dSortKey = "fame";
               self._dSortDir = -1;
            }
            else
            {
               self._rivalDay = null;
            }
            self._keepScroll = true;
            self.renderAll(self._lastData);
         });
         y2 += 24;
         for(var i:int = 0; i < keys.length; i++)
         {
            var lbl:String = keys[i].label != null ? keys[i].label : String(keys[i].key);
            var isCur:Boolean = current == keys[i].key;
            this.menuItem(menu, y2, (isCur ? ">> " : "") + lbl, function(kk:String) : Function
            {
               return function() : void
               {
                  if(forLineups)
                  {
                     self._lineupDay = kk;
                  }
                  else
                  {
                     self._rivalDay = kk;
                  }
                  self._keepScroll = true;
                  self.renderAll(self._lastData);
               };
            }(String(keys[i].key)));
            y2 += 24;
         }
         this._menu = menu;
         this._rootBox.addChild(menu);
      }

      private function setGmTab(tab:String) : void
      {
         _gmTab = tab;
         this.refreshGmTabs();
         this.reportUiState();
         if(_lastData != null)
         {
            _keepScroll = true;
            renderAll(_lastData);
         }
      }

      private function refreshGmTabBtn(idx:int, hover:Boolean = false) : void
      {
         var btn:Sprite = this._gmTabBtns[idx];
         if(btn == null)
         {
            return;
         }
         var active:Boolean = this._gmTabNames[idx] == this._gmTab;
         var fill:uint = active ? 0x2B5F8E : (hover ? 0x1E4B6B : 0x173247);
         var line:uint = active ? 0x5AD1FF : 0x2F6A94;
         btn.graphics.clear();
         btn.graphics.beginFill(fill);
         btn.graphics.lineStyle(active ? 2 : 1, line);
         btn.graphics.drawRoundRect(0, 0, this._gmTabWidths[idx], 18, 4, 4);
         btn.graphics.endFill();
         var tf:TextField = btn.getChildAt(0) as TextField;
         if(tf != null)
         {
            tf.textColor = active ? 0xFFFFFF : 0xBFE3FF;
            tf.defaultTextFormat = new TextFormat("_sans", 11, tf.textColor, active);
            tf.htmlText = "<p align='center'>" + this._gmTabLabels[idx] + "</p>";
         }
      }

      private function refreshGmTabs() : void
      {
         for(var i:int = 0; i < this._gmTabBtns.length; i++)
         {
            this.refreshGmTabBtn(i);
         }
      }

      private function gmRoleName(role:String) : String
      {
         var map:Object = {'commander': 'командующий', 'executive_officer': 'зам. командующего',
            'combat_officer': 'боевой офицер', 'intelligence_officer': 'офицер разведки',
            'quartermaster': 'квартирмейстер', 'officer': 'офицер штаба', 'recruiter': 'вербовщик',
            'personnel_officer': 'офицер по кадрам', 'junior_officer': 'младший офицер',
            'private': 'рядовой'};
         return map[role] != null ? map[role] : (role != null ? role : '-');
      }

      private function gmDumpLines(obj:Object, prefix:String, out:Array, depth:int) : void
      {
         if(depth > 2 || out.length > 60)
         {
            return;
         }
         for(var k:String in obj)
         {
            var v:Object = obj[k];
            if(v is Number || v is String || v is Boolean)
            {
               out.push(prefix + k + ": " + v);
            }
            else if(v is Array)
            {
               out.push(prefix + k + ": [" + (v as Array).length + " items]");
            }
            else if(v != null)
            {
               out.push(prefix + k + ":");
               this.gmDumpLines(v, prefix + "   ", out, depth + 1);
            }
         }
      }

      private function renderSectionHeader(body:Sprite, y:int, title:String, key:String) : int
      {
         var bar:Sprite = new Sprite();
         bar.x = 6;
         bar.y = y;
         bar.graphics.beginFill(0x1A1E27);
         bar.graphics.drawRect(0, 0, 1320, 26);
         bar.graphics.endFill();
         bar.buttonMode = true;
         bar.mouseChildren = false;
         var arrow:String = this._open[key] ? "[-] " : "[+] ";
         var t:TextField = this.mkText(bar, 10, 5, 900, 13, COL_ACC, true);
         t.height = 16;
         t.htmlText = arrow + " " + title;
         bar.addEventListener(MouseEvent.CLICK, function(e:MouseEvent) : void
         {
            _open[key] = !_open[key];
            if(_lastData != null)
            {
               renderAll(_lastData);
            }
         });
         body.addChild(bar);
         return y + 30;
      }

      public function as_setData(data:Object) : void
      {
         this._lastData = data;
         // лимит боёв: пока пользователь не начал вводить своё значение,
         // поле синхронизируется с python-сторой
         if(this._battleLimitText == null && data != null && data.battles_limit != null)
         {
            this._battleLimitText = "" + int(Number(data.battles_limit));
         }
         // 0.23.1: выбранный день сбрасывается, если в новом payload такого
         // дня нет (смена спринта) - иначе дневные режимы тихо показывают нули
         if(data != null && data.keys != null && data.keys.length > 0)
         {
            var dayFound:Boolean = false;
            var rivalFound:Boolean = false;
            for(var kdi:int = 0; kdi < data.keys.length; kdi++)
            {
               if(data.keys[kdi].key == this._lineupDay)
               {
                  dayFound = true;
               }
               if(data.keys[kdi].key == this._rivalDay)
               {
                  rivalFound = true;
               }
            }
            if(this._lineupDay != null && !dayFound)
            {
               this._lineupDay = null;
            }
            if(this._rivalDay != null && !rivalFound)
            {
               this._rivalDay = null;
            }
         }
         // порционные обновления (быстрая фаза → ELO фоном) не сбрасывают позицию скролла
         if(this._contentBottom > 0)
         {
            this._keepScroll = true;
         }
         this.renderAll(data);
      }

      // Вкладки прошлых спринтов удалены (данные по ним сервер не отдаёт).
      // python-хэндлер onSelectSprint остаётся доступным, но UI его не вызывает.

      private var _keepScroll:Boolean = false;

      private function setMode(mode:String) : void
      {
         if(this._mode == mode)
         {
            return;
         }
         this._mode = mode;
         this.refreshModeButtons();
         this.refreshGmTabs();
         this.reportUiState();
         this._scrollY = 0;
         if(this._lastData != null)
         {
            this.renderAll(this._lastData);
         }
      }

      private function reportUiState() : void
      {
         // 0.23.2: python гейтит минутный опрос ГК по режиму панели
         if(this.onUiState != null)
         {
            this.onUiState(this._mode, this._gmTab);
         }
      }

      private function refreshModeButtons() : void
      {
         var drawB:Function = function(b:Sprite, w:int, h:int, active:Boolean) : void
         {
            b.graphics.clear();
            b.graphics.beginFill(active ? 0x1E4B6B : 0x173247);
            b.graphics.lineStyle(1, active ? 0x5AD1FF : 0x2F6A94);
            b.graphics.drawRoundRect(0, 0, w, h, 6, 6);
            b.graphics.endFill();
         };
         if(this._modeBtnS != null)
         {
            drawB(this._modeBtnS, 106, 24, this._mode == "sprints");
         }
         if(this._modeBtnG != null)
         {
            drawB(this._modeBtnG, 76, 24, this._mode == "gm");
         }
      }

      private function renderAll(data:Object) : void
      {
         if(this._body == null)
         {
            return;
         }
         var savedY:Number = this._scrollY;
         var hadContent:Boolean = this._contentBottom > 0;
         while(this._body.numChildren > 0)
         {
            this._body.removeChildAt(0);
         }
         this.hideMenu();
         this._scrollY = this._keepScroll && hadContent ? savedY : 0;
         this._tabs.visible = this._mode != "gm";
         this._tabsGm.visible = this._mode == "gm";
         var y:int = 10;
         if(this._mode == "gm")
         {
            y = this.renderGmContent(data, y);
         }
         else
         {
            y = this.renderSprintBody(data, y);
         }
         this.refreshGmTabs();
         this._contentBottom = y + 10;
         var maxScroll:Number = Math.max(0, this._contentBottom - BODY_H);
         this._scrollY = Math.min(this._scrollY, maxScroll);
         this._keepScroll = true;
         this.applyScroll();
      }

      private function renderGmContent(data:Object, y:int) : int
      {
         var gm:Object = data.gm != null ? data.gm : {};
         var stats:Object = gm.stats != null ? gm.stats : {};
         var provinces:Object = gm.provinces != null ? gm.provinces : [];
         var fronts:Object = gm.fronts != null ? gm.fronts : [];
         var roster:Object = gm.roster != null ? gm.roster : [];
         if(this._info != null)
         {
            // динамические данные вместо захардкоженных этапов/дат
            this._info.htmlText = "Глобальная карта · фронтов: " + fronts.length +
               "  ·  провинций: " + provinces.length + "  ·  " +
               (gm.updated_at != null ? "данные: " + this.fmtTime(gm.updated_at) : "данных ещё нет");
         }
         if(_gmTab == "provinces")
         {
            this.mkText(this._body, 14, y, 260, 11, COL_DIM).htmlText = "Провинция";
            this.mkText(this._body, 290, y, 160, 11, COL_DIM).htmlText = "Карта";
            this.mkText(this._body, 460, y, 150, 11, COL_DIM).htmlText = "Фронт";
            this.mkText(this._body, 620, y, 80, 11, COL_DIM).htmlText = "Прайм";
            this.mkText(this._body, 720, y, 100, 11, COL_DIM).htmlText = "Доход";
            this.mkText(this._body, 840, y, 100, 11, COL_DIM).htmlText = "Ходов";
            this.mkText(this._body, 950, y, 110, 11, COL_DIM).htmlText = "Рота";
            this.mkText(this._body, 1070, y, 240, 11, COL_DIM).htmlText = "Командир";
            y += 16;
            for(var pi2:int = 0; pi2 < provinces.length; pi2++)
            {
               var pv:Object = provinces[pi2];
               var pvRota:String = pv.rota != null ? String(pv.rota) : "";
               var pvCmd:String = pv.rota_commander != null ? String(pv.rota_commander) : "";
               this.addHoverStrip(this._body, 6, y - 2, 1320, 20);
               this.mkText(this._body, 14, y, 260, 12, COL_TEXT).htmlText =
                  pv.province_id_localized != null ? pv.province_id_localized : pv.province_id;
               this.mkText(this._body, 290, y, 160, 12, COL_DIM).htmlText = pv.game_map != null ? pv.game_map : "-";
               this.mkText(this._body, 460, y, 150, 12, COL_TEXT).htmlText =
                  pv.front_name_localized != null ? pv.front_name_localized : pv.front_name;
               this.mkText(this._body, 620, y, 80, 12, COL_ACC).htmlText = pv.prime_time != null ? pv.prime_time : "-";
               this.mkText(this._body, 720, y, 100, 12, COL_TEXT).htmlText = this.fmt(pv.revenue);
               this.mkText(this._body, 840, y, 100, 12, COL_DIM).htmlText = pv.turns_owned != null ? "" + pv.turns_owned : "-";
               this.mkText(this._body, 950, y, 110, 12, pvRota != "" ? COL_ACC : COL_DIM).htmlText =
                  pvRota != "" ? pvRota + " · " + this.gmRotaName(pvRota) : "-";
               this.mkText(this._body, 1070, y, 240, 12, pvCmd != "" ? COL_TEXT : COL_DIM).htmlText =
                  pvCmd != "" ? pvCmd : (pvRota != "" ? "не привязан" : "-");
               y += 20;
            }
            if(provinces.length == 0)
            {
               this.mkText(this._body, 14, y, 1300, 12, COL_DIM).htmlText =
                  "Провинций нет.";
               y += 20;
            }
            var gmEv:Object = data.gm != null && data.gm.events != null ? data.gm.events : [];
            if(gmEv.length > 0)
            {
               this.mkText(this._body, 14, y, 600, 12, COL_ACC, true).htmlText = "Лента изменений";
               y += 16;
               for(var gei:int = 0; gei < gmEv.length && gei < 15; gei++)
               {
                  var ge:Object = gmEv[gei];
                  this.mkText(this._body, 14, y, 130, 12, COL_DIM).htmlText = this.fmtTimeMsk(ge.ts != null ? Number(ge.ts) + 10800 : null);
                  this.mkText(this._body, 154, y, 900, 12, COL_TEXT).htmlText = ge.text;
                  y += 18;
               }
               y += 6;
            }
         }
         else if(_gmTab == "battles")
         {
            var gmObj:Object = data.gm != null ? data.gm : {};
            var gmB:Object = gmObj.battles != null ? gmObj.battles : [];
            if(gmObj.battles_note != null)
            {
               this.mkText(this._body, 14, y, 1300, 12, COL_DIM).htmlText = gmObj.battles_note;
               y += 18;
            }
            var gmPlanned:Object = gmObj.planned_battles != null ? gmObj.planned_battles : [];
            this.mkText(this._body, 14, y, 700, 12, COL_ACC, true).htmlText = "Запланированные и текущие бои ГК";
            y += 16;
            if(gmPlanned.length == 0)
            {
               this.mkText(this._body, 14, y, 1300, 12, COL_DIM).htmlText = "Запланированных боёв нет.";
               y += 20;
            }
            else
            {
               var plCols:Array = [
                  {x:14, w:120, t:"Время"},
                  {x:144, w:56, t:"Рота"},
                  {x:204, w:170, t:"Командир"},
                  {x:374, w:90, t:"Противник"},
                  {x:474, w:120, t:"Провинция"},
                  {x:604, w:150, t:"Карта"},
                  {x:764, w:170, t:"Тип"},
                  {x:944, w:150, t:"Фронт"}];
               for(var pci:int = 0; pci < plCols.length; pci++)
               {
                  var pc:Object = plCols[pci];
                  this.mkText(this._body, pc.x, y, pc.w, 11, COL_DIM).htmlText = pc.t;
               }
               y += 16;
               var plSorted:Array = [];
               for(var pbi:int = 0; pbi < gmPlanned.length; pbi++)
               {
                  plSorted.push(gmPlanned[pbi]);
               }
               plSorted.sort(function(a:Object, b:Object) : int
               {
                  var at:Number = a.time != null ? Number(a.time) : 0;
                  var bt:Number = b.time != null ? Number(b.time) : 0;
                  if(at < bt)
                  {
                     return -1;
                  }
                  if(at > bt)
                  {
                     return 1;
                  }
                  return 0;
               });
               for(var pbj:int = 0; pbj < plSorted.length; pbj++)
               {
                  var pb:Object = plSorted[pbj];
                  var pbRota:String = pb.rota != null ? String(pb.rota) : "";
                  var pbCmd:String = pb.commander != null ? String(pb.commander) : "";
                  if(pbCmd == "" && pb.nick != null && String(pb.nick) != "")
                  {
                     pbCmd = String(pb.nick);
                  }
                  var pbStage:String = pb.stage == "today" ? "сегодня" : (pb.stage == "planned" ? "план" : "");
                  var pbType:String = pb.attack_type_label != null ? String(pb.attack_type_label) : (pb.attack_type != null ? String(pb.attack_type) : "-");
                  if(pbStage != "")
                  {
                     pbType = pbType + " · " + pbStage;
                  }
                  var pbFront:String = pb.front_label != null && String(pb.front_label) != "" ? String(pb.front_label) : (pb.front != null ? String(pb.front) : "-");
                  this.addHoverStrip(this._body, 6, y - 2, 1320, 18);
                  this.mkText(this._body, plCols[0].x, y, plCols[0].w, 12, COL_DIM).htmlText = this.fmtTimeMsk(pb.time);
                  this.mkText(this._body, plCols[1].x, y, plCols[1].w, 12, pbRota != "" ? COL_ACC : COL_DIM, pbRota != "").htmlText = pbRota != "" ? pbRota : "-";
                  this.mkText(this._body, plCols[2].x, y, plCols[2].w, 12, pbCmd != "" ? COL_TEXT : COL_DIM).htmlText =
                     pbCmd != "" ? pbCmd : (pbRota != "" ? "не привязан" : "-");
                  this.mkText(this._body, plCols[3].x, y, plCols[3].w, 12, COL_TEXT).htmlText = pb.enemy != null && pb.enemy != "" ? "" + pb.enemy : "-";
                  this.mkText(this._body, plCols[4].x, y, plCols[4].w, 12, COL_TEXT).htmlText = pb.province != null && pb.province != "" ? "" + pb.province : "-";
                  this.mkText(this._body, plCols[5].x, y, plCols[5].w, 12, COL_DIM).htmlText = pb.map != null && pb.map != "" ? "" + pb.map : "-";
                  this.mkText(this._body, plCols[6].x, y, plCols[6].w, 12, COL_DIM).htmlText = pbType != "" ? pbType : "-";
                  this.mkText(this._body, plCols[7].x, y, plCols[7].w, 12, COL_DIM).htmlText = pbFront;
                  y += 18;
               }
               y += 8;
            }
            this.mkText(this._body, 14, y, 700, 12, COL_ACC, true).htmlText = "Завершённые бои ГК";
            y += 16;
            if(gmB.length == 0)
            {
               this.mkText(this._body, 14, y, 1300, 12, COL_DIM).htmlText =
                  "Бои на ГК пока не собраны — нужен бой на ГК («специальный бой») и «Обновить».";
               y += 20;
            }
            else
            {
               var gbCols:Array = [
                  {x:14, w:120, t:"Время", k:"time"},
                  {x:144, w:56, t:"Рота", k:"rota"},
                  {x:204, w:160, t:"Командир", k:"commander"},
                  {x:368, w:90, t:"Противник", k:"enemy"},
                  {x:462, w:140, t:"Карта", k:"map"},
                  {x:606, w:100, t:"Результат", k:"result"},
                  {x:710, w:60, t:"УБД", k:"ir"},
                  {x:774, w:76, t:"Очки", k:"fame"},
                  {x:854, w:130, t:"Фронт", k:"front"},
                  {x:988, w:140, t:"Провинция", k:"province"}];
               for(var gci:int = 0; gci < gbCols.length; gci++)
               {
                  var gc:Object = gbCols[gci];
                  var gArrow:String = _gmBSortKey == gc.k ? (_gmBSortDir < 0 ? " v" : " ^") : "";
                  var gBtn:Sprite = new Sprite();
                  gBtn.graphics.beginFill(0, 0);
                  gBtn.graphics.drawRect(0, 0, gc.w, 16);
                  gBtn.graphics.endFill();
                  gBtn.x = gc.x;
                  gBtn.y = y - 2;
                  gBtn.buttonMode = true;
                  var gTxt:TextField = this.mkText(gBtn, 0, 2, gc.w, 11, _gmBSortKey == gc.k ? COL_ACC : COL_DIM);
                  gTxt.htmlText = gc.t + gArrow;
                  gBtn.addEventListener(MouseEvent.CLICK, this.makeGmBattleSortHandler(gc.k));
                  this._body.addChild(gBtn);
               }
               y += 16;
               var gSorted:Object = [];
               for(var gbi:int = 0; gbi < gmB.length; gbi++)
               {
                  gSorted.push(gmB[gbi]);
               }
               gSorted.sort(this.makeGmBattleComparator());
               for(var gbj:int = 0; gbj < gSorted.length; gbj++)
               {
                  var gb:Object = gSorted[gbj];
                  var gbRota:String = gb.rota != null ? String(gb.rota) : "";
                  var gbCmd:String = gb.commander != null ? String(gb.commander) : "";
                  if(gbCmd == "" && gb.nick != null && String(gb.nick) != "")
                  {
                     gbCmd = String(gb.nick);
                  }
                  var gbFront:String = gb.front_label != null && String(gb.front_label) != "" ? String(gb.front_label) : (gb.front != null ? String(gb.front) : "-");
                  var gResTxt:String = gb.result == "win" ? "победа" : (gb.result == "loss" ? "поражение" : (gb.result == "draw" ? "ничья" : (gb.result != null && gb.result != "" ? "" + gb.result : "-")));
                  var gResCol:uint = gb.result == "win" ? COL_POS : (gb.result == "loss" ? COL_NEG : 0xE5C07B);
                  this.addHoverStrip(this._body, 6, y - 2, 1320, 18);
                  this.mkText(this._body, gbCols[0].x, y, gbCols[0].w, 12, COL_DIM).htmlText = this.fmtTimeMsk(gb.time);
                  this.mkText(this._body, gbCols[1].x, y, gbCols[1].w, 12, gbRota != "" ? COL_ACC : COL_DIM, gbRota != "").htmlText = gbRota != "" ? gbRota : "-";
                  this.mkText(this._body, gbCols[2].x, y, gbCols[2].w, 12, gbCmd != "" ? COL_TEXT : COL_DIM).htmlText = gbCmd != "" ? gbCmd : "-";
                  this.mkText(this._body, gbCols[3].x, y, gbCols[3].w, 12, COL_TEXT).htmlText = gb.enemy != null && gb.enemy != "" ? "" + gb.enemy : "-";
                  this.mkText(this._body, gbCols[4].x, y, gbCols[4].w, 12, COL_DIM).htmlText = gb.map != null && gb.map != "" ? "" + gb.map : "-";
                  this.mkText(this._body, gbCols[5].x, y, gbCols[5].w, 12, gResCol).htmlText = gResTxt;
                  this.mkText(this._body, gbCols[6].x, y, gbCols[6].w, 12, COL_TEXT).htmlText = gb.ir != null ? "" + gb.ir : "-";
                  this.mkText(this._body, gbCols[7].x, y, gbCols[7].w, 12, Number(gb.fame) >= 0 ? COL_POS : COL_DIM).htmlText = gb.fame != null ? this.fmt(gb.fame, true) : "-";
                  this.mkText(this._body, gbCols[8].x, y, gbCols[8].w, 12, COL_DIM).htmlText = gbFront;
                  this.mkText(this._body, gbCols[9].x, y, gbCols[9].w, 12, COL_DIM).htmlText = gb.province != null ? "" + gb.province : "-";
                  y += 18;
               }
               this.mkText(this._body, 14, y, 700, 12, COL_ACC).htmlText =
                  "Боёв: " + gmB.length + (gmObj.battles_total != null && int(gmObj.battles_total) > gmB.length ? " (показаны последние " + gmB.length + " из " + gmObj.battles_total + ")" : "");
               y += 22;
               var gmLS:Object = gmObj.lineup_stats != null ? gmObj.lineup_stats : [];
               if(gmLS.length > 0)
               {
                  this.mkText(this._body, 14, y, 600, 12, COL_ACC, true).htmlText = "Статистика составов (рот) на ГК";
                  y += 16;
                  this.mkText(this._body, 14, y, 300, 11, COL_DIM).htmlText = "Состав";
                  this.mkText(this._body, 324, y, 80, 11, COL_DIM).htmlText = "Боёв";
                  this.mkText(this._body, 414, y, 80, 11, COL_DIM).htmlText = "Побед";
                  this.mkText(this._body, 504, y, 90, 11, COL_DIM).htmlText = "Поражений";
                  this.mkText(this._body, 604, y, 80, 11, COL_DIM).htmlText = "%";
                  y += 16;
                  for(var gli:int = 0; gli < gmLS.length; gli++)
                  {
                     var gl:Object = gmLS[gli];
                     this.addHoverStrip(this._body, 6, y - 2, 1320, 18);
                     this.mkText(this._body, 14, y, 300, 12, COL_TEXT).htmlText = gl.name;
                     this.mkText(this._body, 324, y, 80, 12, COL_TEXT).htmlText = "" + gl.battles;
                     this.mkText(this._body, 414, y, 80, 12, COL_POS).htmlText = "" + gl.wins;
                     this.mkText(this._body, 504, y, 90, 12, COL_NEG).htmlText = "" + gl.losses;
                     this.mkText(this._body, 604, y, 80, 12, COL_TEXT).htmlText = gl.winrate != null ? gl.winrate + "%" : "-";
                     y += 18;
                  }
                  y += 6;
               }
            }
         }
         else if(_gmTab == "grid")
         {
            // доска «сетка боёв прайма»: провинции прайма + буква роты A-T
            this.mkText(this._body, 14, y, 1300, 12, COL_ACC, true).htmlText = "Сетка боёв прайма — закрепление рот A-T за провинциями";
            y += 16;
            this.mkText(this._body, 14, y, 200, 11, COL_DIM).htmlText = "Провинция";
            this.mkText(this._body, 224, y, 140, 11, COL_DIM).htmlText = "Карта";
            this.mkText(this._body, 374, y, 130, 11, COL_DIM).htmlText = "Фронт";
            this.mkText(this._body, 514, y, 60, 11, COL_DIM).htmlText = "Прайм";
            this.mkText(this._body, 584, y, 50, 11, COL_DIM).htmlText = "Ходов";
            this.mkText(this._body, 644, y, 150, 11, COL_DIM).htmlText = "Бой";
            this.mkText(this._body, 804, y, 120, 11, COL_DIM).htmlText = "Рота";
            this.mkText(this._body, 934, y, 140, 11, COL_DIM).htmlText = "Командир";
            y += 16;
            var gmGridRows:Object = data.gm != null && data.gm.grid_rows != null ? data.gm.grid_rows : [];
            if(gmGridRows.length == 0)
            {
               this.mkText(this._body, 14, y, 1300, 12, COL_DIM).htmlText =
                  "Нет данных для сетки — нажмите «Обновить».";
               y += 20;
            }
            for(var gi2:int = 0; gi2 < gmGridRows.length; gi2++)
            {
               var gp:Object = gmGridRows[gi2];
               var gpKey:String = gp.key != null ? String(gp.key) : gmProvKey(gp.province_id != null ? String(gp.province_id) : "");
               var gpName:String = gp.name != null ? String(gp.name) : (gp.province_id != null ? String(gp.province_id) : "-");
               var gpRota:String = gp.rota != null ? String(gp.rota) : "";
               var gpCmd:String = gp.rota_commander != null ? String(gp.rota_commander) : "";
               var gpBattle:String = "-";
               if(gp.planned_time != null)
               {
                  gpBattle = this.fmtTimeMsk(gp.planned_time);
                  if(gp.enemy != null && String(gp.enemy) != "")
                  {
                     gpBattle += " · " + String(gp.enemy);
                  }
               }
               var gpMap:String = gp.map != null && String(gp.map) != "" ? String(gp.map) : "-";
               var gpFront:String = gp.front_label != null && String(gp.front_label) != "" ? String(gp.front_label) : (gp.front != null && String(gp.front) != "" ? String(gp.front) : "-");
               var gpPrime:String = gp.prime_time != null && String(gp.prime_time) != "" ? String(gp.prime_time) : "-";
               var gpTurns:String = gp.turns_owned != null ? "" + gp.turns_owned : "-";
               this.addHoverStrip(this._body, 6, y - 2, 1320, 24);
               this.mkText(this._body, 14, y, 200, 12, COL_TEXT).htmlText = gpName;
               this.mkText(this._body, 224, y, 140, 12, COL_DIM).htmlText = gpMap;
               this.mkText(this._body, 374, y, 130, 12, COL_TEXT).htmlText = gpFront;
               this.mkText(this._body, 514, y, 60, 12, COL_ACC).htmlText = gpPrime;
               this.mkText(this._body, 584, y, 50, 12, COL_DIM).htmlText = gpTurns;
               this.mkText(this._body, 644, y, 150, 12, COL_DIM).htmlText = gpBattle;
               this.mkText(this._body, 804, y, 120, 12, gpRota != "" ? COL_ACC : COL_DIM, gpRota != "").htmlText =
                  gpRota != "" ? gpRota + " · " + this.gmRotaName(gpRota) : "-";
               this.mkText(this._body, 934, y, 140, 12, gpCmd != "" ? COL_TEXT : COL_DIM).htmlText =
                  gpCmd != "" ? gpCmd : (gpRota != "" ? "не привязан" : "-");
               this.mkButton(this._body, 1084, y - 3, 220, 22,
                  gpRota != "" ? "Рота " + gpRota + " — сменить" : "выбрать роту...",
                  this.makeGridBtnHandler(gpKey, y + 26), gpRota != "");
               y += 24;
            }
            y += 4;
            var gmAllRotas:Object = data.gm != null && data.gm.rotas != null ? data.gm.rotas : [];
            var assignedRotas:Array = [];
            for(var grj:int = 0; grj < gmAllRotas.length; grj++)
            {
               var grr:Object = gmAllRotas[grj];
               if(grr != null && grr.commander != null && String(grr.commander) != "")
               {
                  assignedRotas.push(String(grr.letter) + " (" + String(grr.commander) + ")");
               }
            }
            this.mkText(this._body, 14, y, 1300, 12, COL_TEXT).htmlText =
               "Привязанные командиры: " + (assignedRotas.length > 0 ? assignedRotas.join("  ·  ") : "пока никого");
            y += 18;
            this.mkText(this._body, 14, y, 1300, 12, COL_DIM).htmlText =
               "Назначение хранится локально. Командиров к буквам A-T удобнее привязывать во вкладке «Роты».";
            y += 20;
         }
         else if(_gmTab == "rotas")
         {
            var gmRotas:Object = data.gm != null && data.gm.rotas != null ? data.gm.rotas : [];
            this.mkText(this._body, 14, y, 1300, 12, COL_ACC, true).htmlText =
               "Роты ГК (составы A–T) — нажмите на командира, чтобы привязать игрока";
            y += 16;
            this.mkText(this._body, 14, y, 500, 11, COL_DIM).htmlText = "Рота";
            this.mkText(this._body, 220, y, 120, 11, COL_DIM).htmlText = "Буква";
            this.mkText(this._body, 350, y, 130, 11, COL_DIM).htmlText = "Боёв";
            this.mkText(this._body, 450, y, 80, 11, COL_DIM).htmlText = "Побед";
            this.mkText(this._body, 540, y, 100, 11, COL_DIM).htmlText = "Поражений";
            this.mkText(this._body, 650, y, 70, 11, COL_DIM).htmlText = "%";
            this.mkText(this._body, 730, y, 270, 11, COL_DIM).htmlText = "Провинции";
            this.mkText(this._body, 1000, y, 320, 11, COL_DIM).htmlText = "Командир";
            y += 16;
            var rotaList:Array = [];
            if(gmRotas.length > 0)
            {
               for(var rti:int = 0; rti < gmRotas.length; rti++)
               {
                  rotaList.push(gmRotas[rti]);
               }
            }
            else
            {
               for(var rti2:int = 0; rti2 < ROTA_LETTERS.length; rti2++)
               {
                  rotaList.push({letter:ROTA_LETTERS[rti2], name:ROTA_NAMES[rti2], commander:"",
                     battles:0, wins:0, losses:0, winrate:"-", provinces:[]});
               }
            }
            for(var rtj:int = 0; rtj < rotaList.length; rtj++)
            {
               var rt:Object = rotaList[rtj];
               if(rt == null)
               {
                  continue;
               }
               var rtLetter:String = rt.letter != null ? String(rt.letter).toUpperCase() : "";
               if(rtLetter == "")
               {
                  continue;
               }
               var rtName:String = rt.name != null ? String(rt.name) : this.gmRotaName(rtLetter);
               var rtCmd:String = rt.commander != null ? String(rt.commander) : "";
               var rtProvs:String = "-";
               if(rt.provinces is Array && (rt.provinces as Array).length > 0)
               {
                  rtProvs = (rt.provinces as Array).join(", ");
               }
               this.addHoverStrip(this._body, 6, y - 2, 1320, 24);
               this.mkText(this._body, 14, y, 36, 13, rtCmd != "" ? COL_ACC : COL_DIM, true).htmlText = rtLetter;
               this.mkText(this._body, 50, y, 160, 12, COL_TEXT).htmlText = rtName;
               this.mkText(this._body, 220, y, 120, 12, COL_DIM).htmlText = "Рота " + rtLetter;
               this.mkText(this._body, 350, y, 130, 12, COL_TEXT).htmlText = rt.battles != null ? "" + rt.battles : "0";
               this.mkText(this._body, 450, y, 80, 12, COL_POS).htmlText = rt.wins != null ? "" + rt.wins : "0";
               this.mkText(this._body, 540, y, 100, 12, COL_NEG).htmlText = rt.losses != null ? "" + rt.losses : "0";
               this.mkText(this._body, 650, y, 70, 12, COL_TEXT).htmlText = rt.winrate != null ? String(rt.winrate) : "-";
               this.mkText(this._body, 730, y, 260, 12, COL_DIM).htmlText = rtProvs;
               this.mkButton(this._body, 1000, y - 3, 310, 22,
                  rtCmd != "" ? rtCmd + " — сменить" : "назначить командира...",
                  this.makeRotaBindBtnHandler(rtLetter, y + 26), rtCmd != "");
               y += 24;
            }
            y += 4;
            var gmCands:Object = data.gm != null && data.gm.candidates != null ? data.gm.candidates : [];
            this.mkText(this._body, 14, y, 1300, 12, COL_DIM).htmlText =
               "Игроков для поиска: " + (gmCands != null && gmCands.length != null ? gmCands.length : 0) +
               ". Привязка локальная, заявку в игре не подаёт.";
            y += 18;
         }
         else if(_gmTab == "players")
         {
            this.mkText(this._body, 14, y, 260, 11, COL_DIM).htmlText = "Игрок";
            this.mkText(this._body, 290, y, 220, 11, COL_DIM).htmlText = "Роль";
            this.mkText(this._body, 520, y, 160, 11, COL_DIM).htmlText = "В клане с";
            y += 16;
            for(var ri2:int = 0; ri2 < roster.length; ri2++)
            {
               var rm:Object = roster[ri2];
               this.addHoverStrip(this._body, 6, y - 2, 1320, 20);
               this.mkText(this._body, 14, y, 260, 12, COL_TEXT).htmlText =
                  rm.nickname != null ? rm.nickname : (rm.account_id != null ? "аккаунт " + rm.account_id : "-");
               this.mkText(this._body, 290, y, 220, 12, COL_DIM).htmlText = this.gmRoleName(rm.role_name);
               this.mkText(this._body, 520, y, 160, 12, COL_DIM).htmlText =
                  rm.joined_at != null ? String(rm.joined_at).substr(0, 10) : "-";
               y += 18;
            }
            if(roster.length == 0)
            {
               this.mkText(this._body, 14, y, 1300, 12, COL_DIM).htmlText = "Ростер не получен.";
               y += 20;
            }
         }
         else
         {
            var bp:Number = Number(stats.battles_played);
            var bw:Number = Number(stats.battles_won);
            this.mkText(this._body, 14, y, 1300, 12, COL_ACC, true).htmlText = "Статистика клана на ГК";
            y += 16;
            this.mkText(this._body, 14, y, 1300, 12, COL_TEXT).htmlText =
               "Боёв: " + this.fmt(stats.battles_played) +
               "  ·  побед: " + this.fmt(stats.battles_won) +
               "  ·  поражений: " + this.fmt(stats.battles_lost) +
               "  ·  винрейт: " + (bp > 0 ? (100.0 * bw / bp).toFixed(1) + "%" : "-");
            y += 18;
            this.mkText(this._body, 14, y, 1300, 12, COL_TEXT).htmlText =
               "Провинций захвачено: " + this.fmt(stats.provinces_captured) +
               "  ·  держим сейчас: " + this.fmt(stats.provinces_count) +
               "  ·  очки влияния: " + this.fmt(stats.influence_points);
            y += 18;
            this.mkText(this._body, 14, y, 1300, 12, COL_TEXT).htmlText =
               "По уровням: 6 ур. " + this.fmt(stats.battles_won_on_6_level) + "/" + this.fmt(stats.battles_played_on_6_level) +
               "  ·  8 ур. " + this.fmt(stats.battles_won_on_8_level) + "/" + this.fmt(stats.battles_played_on_8_level) +
               "  ·  10 ур. " + this.fmt(stats.battles_won_on_10_level) + "/" + this.fmt(stats.battles_played_on_10_level);
            y += 20;
            // рейтинг клана на ГК (ratings/clans): ЭЛО по уровням + активность
            var gmRaw:Object = gm.raw != null ? gm.raw : {};
            var rcList:Object = gmRaw.ratings_clans != null ? gmRaw.ratings_clans : [];
            if(rcList.length > 0)
            {
               var rc0:Object = rcList[0];
               this.mkText(this._body, 14, y, 1300, 12, COL_TEXT).htmlText =
                  "Рейтинг ГК (ЭЛО): 10 ур. " + this.fmt(rc0.gm_elo_rating_10) +
                  "  ·  8 ур. " + this.fmt(rc0.gm_elo_rating_8) +
                  "  ·  6 ур. " + this.fmt(rc0.gm_elo_rating_6) +
                  "  ·  боёв ГК за 28 дней: " + this.fmt(rc0.gm_battles_count_28d);
               y += 18;
            }
            var ovRotas:Object = data.gm != null && data.gm.rotas != null ? data.gm.rotas : [];
            var ovBound:Array = [];
            for(var ori:int = 0; ori < ovRotas.length; ori++)
            {
               var oro:Object = ovRotas[ori];
               if(oro != null && oro.commander != null && String(oro.commander) != "")
               {
                  ovBound.push(String(oro.letter) + " — " + String(oro.commander));
               }
            }
            this.mkText(this._body, 14, y, 1300, 12, COL_TEXT).htmlText =
               "Роты ГК: " + (ovBound.length > 0 ? ovBound.join("  ·  ") : "командиры не привязаны (вкладка «Роты»)");
            y += 18;
            this.mkText(this._body, 14, y, 1300, 12, COL_ACC, true).htmlText = "Фронты";
            y += 16;
            for(var fi3:int = 0; fi3 < fronts.length; fi3++)
            {
               var fr:Object = fronts[fi3];
               this.mkText(this._body, 14, y, 1300, 12, COL_TEXT).htmlText =
                  "Фронт «" + fr.front_name_localized + "»  ·  техника " + fr.min_vehicle_level + "-" + fr.max_vehicle_level + " ур.";
               y += 16;
            }
            if(fronts.length == 0)
            {
               this.mkText(this._body, 14, y, 1300, 12, COL_DIM).htmlText = "Фронты не получены.";
               y += 16;
            }
         }
         return y;
      }

      private function renderSprintBody(data:Object, y:int) : int
      {
         var self:SHPointsPanel = this;

         // читаются и в «Боях» (колонка ЭЛО), и в «Соперниках» — объявлены наверху,
         // т.к. присвоение ниже по коду до секции боёв не доходит
         var rawB:Object = data.raw_battles != null ? data.raw_battles : [];
         var eloMap:Object = data.elo_by_clan != null ? data.elo_by_clan : {};

         var sp:Object = data.sprint != null ? data.sprint : {};
         if(this._info != null)
         {
            this._info.htmlText = "Спринт #" + (sp.sprint_number != null ? sp.sprint_number : "?") +
               " (" + (sp.sprint_type != null ? sp.sprint_type : "") + ") " +
               this.fmtDate(sp.sprint_start_date) + " - " + this.fmtDate(sp.sprint_end_date) +
               "  ·  очки клана: " + this.fmt(data.my_clan_fame) +
               (data.clan_place != null ? "  ·  место #" + data.clan_place : "") +
               "  ·  личные: " + this.fmt(data.my_fame);
         }
         var y:int = 10;

         // ---- lineups ----
         var lineups:Object = data.lineups != null ? data.lineups : [];
         this._sectionY["lineups"] = y;
         y = this.renderSectionHeader(this._body, y, "Составы (" + lineups.length + ")", "lineups");
         if(lineups.length == 0 && data.status == "loading")
         {
            var loadTxt:TextField = this.mkText(this._body, 14, y, 800, 12, COL_DIM);
            loadTxt.htmlText = "Загрузка данных спринта... (10-30 сек)";
            y += 24;
         }
         if(this._open.lineups)
         {
            // дневной режим: выбран прайм-день в выпадающем списке — колонки
            // показывают бои/победы/поражения/%/очки этого дня (python by_key)
            var dayMode:Boolean = _lineupDay != null && _lineupDay != "";
            var cols:Array = null;
            if(dayMode)
            {
               cols = [
                  {x:14, w:290, t:"Командир", k:"name"},
                  {x:324, w:80, t:"Боёв", k:"battles"},
                  {x:420, w:80, t:"Побед", k:"wins"},
                  {x:516, w:80, t:"Поражений", k:"loss"},
                  {x:612, w:80, t:"%", k:"winrate"},
                  {x:708, w:140, t:"Очки", k:"fame"},
                  {x:864, w:110, t:"ЭЛО ср.", k:"elo"}];
            }
            else
            {
               cols = [
                  {x:14, w:260, t:"Командир", k:"name"},
                  {x:284, w:70, t:"Боёв", k:"battles"},
                  {x:364, w:70, t:"%", k:"winrate"},
                  {x:444, w:130, t:"Очки", k:"fame"},
                  {x:584, w:100, t:"Ср/бой", k:"avg"},
                  {x:694, w:90, t:"Доля", k:"share"},
                  {x:794, w:100, t:"ЭЛО ср.", k:"elo"},
                  {x:904, w:120, t:"Посл. прайм", k:"last"}];
            }
            var dayBtnY:int = y - 2;
            this.mkButton(this._body, 1052, dayBtnY, 186, 18,
               this.dayLabelText(data, _lineupDay, "весь спринт"),
               this.makeDayBtnHandler(1052, dayBtnY + 20, "весь спринт", true));
            for(var ci:int = 0; ci < cols.length; ci++)
            {
               var c:Object = cols[ci];
               if(c.k == "name")
               {
                  this.mkText(this._body, c.x, y, c.w, 11, COL_DIM).htmlText = c.t;
               }
               else
               {
                  var curSortKey:String = dayMode ? _dSortKey : _sortKey;
                  var curSortDir:int = dayMode ? _dSortDir : _sortDir;
                  var arrowTxt:String = "";
                  if(curSortKey == c.k)
                  {
                     arrowTxt = curSortDir < 0 ? " v" : " ^";
                  }
                  var hBtn:Sprite = new Sprite();
                  hBtn.graphics.beginFill(0, 0);
                  hBtn.graphics.drawRect(0, 0, c.w, 16);
                  hBtn.graphics.endFill();
                  hBtn.x = c.x;
                  hBtn.y = y - 2;
                  hBtn.buttonMode = true;
                  var ht:TextField = this.mkText(hBtn, 0, 2, c.w, 11, curSortKey == c.k ? COL_ACC : COL_DIM);
                  ht.htmlText = c.t + arrowTxt;
                  hBtn.addEventListener(MouseEvent.CLICK, dayMode ? this.makeDaySortHandler(c.k) : this.makeSortHandler(c.k));
                  this._body.addChild(hBtn);
               }
            }
            y += 16;
            var sorted:Object = [];
            for(var li:int = 0; li < lineups.length; li++)
            {
               sorted.push(lineups[li]);
            }
            // средний ЭЛО соперников по составам (колонка + сортировка);
            // считается до сортировки, чтобы компаратор не пересчитывал его
            var eloByLineup:Object = {};
            for(var eli:int = 0; eli < lineups.length; eli++)
            {
               eloByLineup[lineups[eli].name] = this.lineupAvgElo(rawB, eloMap, lineups[eli].name, dayMode ? _lineupDay : null);
            }
            if(dayMode)
            {
               sorted.sort(function(a:Object, b:Object) : int
               {
                  var av:Number;
                  var bv:Number;
                  if(self._dSortKey == "elo")
                  {
                     av = eloByLineup[a.name] != null ? Number(eloByLineup[a.name]) : -1e9;
                     bv = eloByLineup[b.name] != null ? Number(eloByLineup[b.name]) : -1e9;
                     return (av - bv) * self._dSortDir;
                  }
                  var da:Object = a.by_key != null && a.by_key[_lineupDay] != null ? a.by_key[_lineupDay] : null;
                  var db:Object = b.by_key != null && b.by_key[_lineupDay] != null ? b.by_key[_lineupDay] : null;
                  av = self.dayVal(da, self._dSortKey);
                  bv = self.dayVal(db, self._dSortKey);
                  return (av - bv) * self._dSortDir;
               });
            }
            else
            {
               sorted.sort(function(a:Object, b:Object) : int
               {
                  var av:Number = 0;
                  var bv:Number = 0;
                  if(_sortKey == "name")
                  {
                     return String(a.name).localeCompare(String(b.name)) * self._sortDir;
                  }
                  if(_sortKey == "elo")
                  {
                     av = eloByLineup[a.name] != null ? Number(eloByLineup[a.name]) : -1e9;
                     bv = eloByLineup[b.name] != null ? Number(eloByLineup[b.name]) : -1e9;
                     return (av - bv) * self._sortDir;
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
            }
            for(var i:int = 0; i < sorted.length; i++)
            {
               var l:Object = sorted[i];
               var isMe:Boolean = l.name == data.my_commander || (l.members != null && l.members.indexOf(data.my_commander) >= 0);
               var rowBtn:Sprite = new Sprite();
               rowBtn.graphics.beginFill(0, 0);
               rowBtn.graphics.drawRect(6, y - 2, 1320, 20);
               rowBtn.graphics.endFill();
               var lineupName:String = l.name;
               this.addRowHoverHandlers(rowBtn, 1320, 20, y);
               rowBtn.addEventListener(MouseEvent.RIGHT_CLICK, this.makeRowRmbHandler(lineupName, y));
               this._body.addChild(rowBtn);
               if(isMe)
               {
                  var hl:Sprite = new Sprite();
                  hl.graphics.beginFill(COL_HL);
                  hl.graphics.drawRect(6, y - 2, 1320, 20);
                  hl.graphics.endFill();
                  this._body.addChild(hl);
                  this.drawStar(this._body, cols[0].x + 7, y + 8, 8, 0xFFD700);
               }
               this.mkText(this._body, cols[0].x + (isMe ? 18 : 0), y, cols[0].w - (isMe ? 18 : 0), 12, isMe ? 0xFFD700 : COL_TEXT).htmlText = l.name;
               if(l.grouped == true)
               {
                  this.drawMergeIcon(this._body, cols[0].x + cols[0].w - 14, y + 8, 6.5, 0x5AD1FF);
               }
               var ds:Object = dayMode && l.by_key != null && l.by_key[_lineupDay] != null ? l.by_key[_lineupDay] : null;
               if(dayMode)
               {
                  this.mkText(this._body, cols[1].x, y, cols[1].w, 12, COL_TEXT).htmlText = ds != null ? "" + ds.battles : "0";
                  this.mkText(this._body, cols[2].x, y, cols[2].w, 12, COL_POS).htmlText = ds != null ? "" + ds.wins : "0";
                  this.mkText(this._body, cols[3].x, y, cols[3].w, 12, COL_NEG).htmlText = ds != null ? "" + ds.losses : "0";
                  var dWrTf:TextField = this.mkText(this._body, cols[4].x, y, cols[4].w, 12, COL_TEXT);
                  dWrTf.htmlText = ds != null && Number(ds.battles) > 0 ? (100.0 * Number(ds.wins) / Number(ds.battles)).toFixed(1) + "%" : "-";
                  var dFameTf:TextField = this.mkText(this._body, cols[5].x, y, cols[5].w, 12, ds != null && Number(ds.fame) >= 0 ? COL_POS : COL_NEG, true);
                  dFameTf.htmlText = ds != null ? this.fmt(ds.fame, true) : "-";
                  var dEloTf:TextField = this.mkText(this._body, cols[6].x, y, cols[6].w, 12, eloByLineup[l.name] != null ? COL_ACC : COL_DIM);
                  dEloTf.htmlText = eloByLineup[l.name] != null ? "" + eloByLineup[l.name] : "-";
               }
               else
               {
                  this.mkText(this._body, cols[1].x, y, cols[1].w, 12, COL_TEXT).htmlText = "" + l.battles;
                  this.mkText(this._body, cols[2].x, y, cols[2].w, 12, COL_TEXT).htmlText =
                     (l.winrate != null ? l.winrate + "%" : "-");
                  var fameTf:TextField = this.mkText(this._body, cols[3].x, y, cols[3].w, 12, Number(l.fame) >= 0 ? COL_POS : COL_NEG, true);
                  fameTf.htmlText = this.fmt(l.fame);
                  this.mkText(this._body, cols[4].x, y, cols[4].w, 12, COL_TEXT).htmlText = this.fmt(l.avg, true);
                  this.mkText(this._body, cols[5].x, y, cols[5].w, 12, COL_TEXT).htmlText =
                     (l.share != null ? l.share + "%" : "-");
                  var leTf:TextField = this.mkText(this._body, cols[6].x, y, cols[6].w, 12, eloByLineup[l.name] != null ? COL_ACC : COL_DIM);
                  leTf.htmlText = eloByLineup[l.name] != null ? "" + eloByLineup[l.name] : "-";
                  this.mkText(this._body, cols[7].x, y, cols[7].w, 12, COL_TEXT).htmlText =
                     (l.last_fame != null ? this.fmt(l.last_fame, true) : "-");
               }
               var menuBtn:Sprite = new Sprite();
               menuBtn.graphics.beginFill(0x173247);
               menuBtn.graphics.lineStyle(1, 0x2F6A94);
               menuBtn.graphics.drawRoundRect(0, 0, 30, 15, 4, 4);
               menuBtn.graphics.endFill();
               menuBtn.x = 1290;
               menuBtn.y = y - 1;
               menuBtn.buttonMode = true;
               var dots:TextField = new TextField();
               dots.x = 0;
               dots.y = 0;
               dots.width = 30;
               dots.height = 14;
               dots.selectable = false;
               dots.mouseEnabled = false;
               dots.defaultTextFormat = new TextFormat("_sans", 10, 0xBFE3FF, true);
               dots.htmlText = "<p align=\'center\'>...</p>";
               menuBtn.addChild(dots);
               menuBtn.addEventListener(MouseEvent.CLICK, this.makeMenuBtnHandler(lineupName, menuBtn));
               this._body.addChild(menuBtn);
               y += 22;
            }
            if(dayMode)
            {
               // итоговая строка за выбранный день по всем составам
               var tB:int = 0;
               var tW:int = 0;
               var tL:int = 0;
               var tFame:Number = 0;
               for(var tdi:int = 0; tdi < lineups.length; tdi++)
               {
                  var tds:Object = lineups[tdi].by_key != null && lineups[tdi].by_key[_lineupDay] != null ? lineups[tdi].by_key[_lineupDay] : null;
                  if(tds != null)
                  {
                     tB += Number(tds.battles);
                     tW += Number(tds.wins);
                     tL += Number(tds.losses);
                     tFame += Number(tds.fame);
                  }
               }
               var tBar:Sprite = new Sprite();
               tBar.graphics.beginFill(0x1A1E27);
               tBar.graphics.drawRect(6, y - 2, 1320, 20);
               tBar.graphics.endFill();
               this._body.addChild(tBar);
               this.mkText(this._body, cols[0].x, y, cols[0].w, 12, COL_ACC, true).htmlText = "Итого за день";
               this.mkText(this._body, cols[1].x, y, cols[1].w, 12, COL_ACC, true).htmlText = "" + tB;
               this.mkText(this._body, cols[2].x, y, cols[2].w, 12, COL_POS, true).htmlText = "" + tW;
               this.mkText(this._body, cols[3].x, y, cols[3].w, 12, COL_NEG, true).htmlText = "" + tL;
               this.mkText(this._body, cols[4].x, y, cols[4].w, 12, COL_ACC, true).htmlText = tB > 0 ? (100.0 * tW / tB).toFixed(1) + "%" : "-";
               this.mkText(this._body, cols[5].x, y, cols[5].w, 12, COL_ACC, true).htmlText = this.fmt(tFame, true);
               var tElo:Object = this.lineupAvgElo(rawB, eloMap, null, _lineupDay);
               this.mkText(this._body, cols[6].x, y, cols[6].w, 12, COL_ACC, true).htmlText = tElo != null ? "" + tElo : "-";
               y += 22;
            }
            y += 6;
         }

         // ---- matrix (prime x lineup) ----
         var keys:Object = data.keys != null ? data.keys : [];
         this._sectionY["matrix"] = y;
         y = this.renderSectionHeader(this._body, y, "Матрица праймов (праймов: " + keys.length + ", составов: " + lineups.length + ")", "matrix");
         if(this._open.matrix && lineups.length > 0 && keys.length > 0)
         {
            // режим ячеек: очки | бои | победы | % побед (python by_key)
            this.mkButton(this._body, 14, y, 64, 18, "Очки", function() : void
            {
               setMatrixMode("fame");
            }, _mMode == "fame");
            this.mkButton(this._body, 84, y, 56, 18, "Бои", function() : void
            {
               setMatrixMode("battles");
            }, _mMode == "battles");
            this.mkButton(this._body, 146, y, 74, 18, "Победы", function() : void
            {
               setMatrixMode("wins");
            }, _mMode == "wins");
            this.mkButton(this._body, 226, y, 50, 18, "%", function() : void
            {
               setMatrixMode("wr");
            }, _mMode == "wr");
            y += 24;
            var nameW:int = 180;
            var mCount:int = lineups.length;
            var colW:int = Math.max(52, Math.min(180, Math.floor((1320 - nameW) / mCount)));
            var mtxHead:TextField = this.mkText(this._body, 14, y, nameW - 6, 10, COL_DIM);
            mtxHead.htmlText = "Прайм / Состав";
            for(var mi:int = 0; mi < mCount; mi++)
            {
               var ml:Object = lineups[mi];
               var shortName:String = ml.name.length > Math.floor(colW / 6) ? ml.name.substr(0, Math.floor(colW / 6)) : ml.name;
               var mtxIsMe:Boolean = ml.name == data.my_commander || (ml.members != null && ml.members.indexOf(data.my_commander) >= 0);
               var mtxTf:TextField = this.mkText(this._body, nameW + mi * colW, y, colW - 4, 10, mtxIsMe ? 0xFFD700 : COL_DIM, mtxIsMe);
               mtxTf.htmlText = shortName;
            }
            y += 14;
            for(var ki:int = 0; ki < keys.length; ki++)
            {
               var kObj:Object = keys[ki];
               if(ki % 2 == 1)
               {
                  var stripe:Sprite = new Sprite();
                  stripe.graphics.beginFill(0x181C24);
                  stripe.graphics.drawRect(6, y - 2, 1320, 16);
                  stripe.graphics.endFill();
                  this._body.addChildAt(stripe, 0);
               }
               this.addHoverStrip(this._body, 6, y - 2, 1320, 17);
               var lbl:TextField = this.mkText(this._body, 14, y, nameW - 6, 11, COL_TEXT);
               lbl.htmlText = kObj.label;
               var pFame:Number = 0;
               var pBattles:int = 0;
               var pWins:int = 0;
               for(var lj:int = 0; lj < mCount; lj++)
               {
                  var lc:Object = lineups[lj];
                  var dsM:Object = lc.by_key != null && lc.by_key[kObj.key] != null ? lc.by_key[kObj.key] : null;
                  var cellTxt:String = "·";
                  var cellCol:uint = 0x3A414D;
                  if(_mMode == "fame")
                  {
                     var val:Object = lc.fame_by_key != null ? lc.fame_by_key[kObj.key] : null;
                     if(val != null)
                     {
                        pFame = pFame + Number(val);
                        cellTxt = this.fmt(val, true);
                        cellCol = Number(val) >= 0 ? COL_POS : COL_NEG;
                     }
                  }
                  else if(dsM != null)
                  {
                     pBattles += Number(dsM.battles);
                     pWins += Number(dsM.wins);
                     if(_mMode == "battles")
                     {
                        cellTxt = "" + dsM.battles;
                        cellCol = COL_TEXT;
                     }
                     else if(_mMode == "wins")
                     {
                        cellTxt = "" + dsM.wins;
                        cellCol = COL_POS;
                     }
                     else
                     {
                        cellTxt = (100.0 * Number(dsM.wins) / Number(dsM.battles)).toFixed(0) + "%";
                        cellCol = Number(dsM.wins) * 2 >= Number(dsM.battles) ? COL_POS : COL_NEG;
                     }
                  }
                  var cell:TextField = this.mkText(this._body, nameW + lj * colW, y, colW - 4, 11, cellCol);
                  cell.htmlText = cellTxt;
               }
               var psTxt:String = "-";
               if(_mMode == "fame")
               {
                  psTxt = this.fmt(pFame, true);
               }
               else if(_mMode == "battles")
               {
                  psTxt = "" + pBattles;
               }
               else if(_mMode == "wins")
               {
                  psTxt = "" + pWins;
               }
               else if(pBattles > 0)
               {
                  psTxt = (100.0 * pWins / pBattles).toFixed(0) + "%";
               }
               var ps:TextField = this.mkText(this._body, nameW - 62, y, 60, 11, COL_DIM);
               ps.htmlText = psTxt;
               y += 17;
            }
            var thl:TextField = this.mkText(this._body, 14, y, nameW - 6, 11, COL_ACC, true);
            thl.htmlText = "Σ составу";
            for(var tj:int = 0; tj < mCount; tj++)
            {
               var tl:Object = lineups[tj];
               var tIsMe:Boolean = tl.name == data.my_commander || (tl.members != null && tl.members.indexOf(data.my_commander) >= 0);
               var sumB:int = 0;
               var sumW:int = 0;
               if(tl.by_key != null)
               {
                  for(var sk:String in tl.by_key)
                  {
                     sumB += Number(tl.by_key[sk].battles);
                     sumW += Number(tl.by_key[sk].wins);
                  }
               }
               var tTxt:String = "-";
               if(_mMode == "fame")
               {
                  tTxt = this.fmt(tl.fame, true);
               }
               else if(_mMode == "battles")
               {
                  tTxt = "" + sumB;
               }
               else if(_mMode == "wins")
               {
                  tTxt = "" + sumW;
               }
               else if(sumB > 0)
               {
                  tTxt = (100.0 * sumW / sumB).toFixed(0) + "%";
               }
               var ttf:TextField = this.mkText(this._body, nameW + tj * colW, y, colW - 4, 11, tIsMe ? 0xFFD700 : COL_ACC, true);
               ttf.htmlText = tTxt;
            }
            y += 20;
         }

         // ---- players ----
         var players:Object = data.players != null ? data.players : [];
         var totalPages:int = Math.max(1, Math.ceil(players.length / this._playerPageSize));
         if(this._playerPage >= totalPages)
         {
            this._playerPage = totalPages - 1;
         }
         this._sectionY["players"] = y;
         if(players.length > 0)
         y = this.renderSectionHeader(this._body, y, "Игроки клана (" + players.length + ")", "players");
         if(this._open.players)
         {
            this.mkText(this._body, 14, y, 48, 11, COL_DIM).htmlText = "#";
            this.mkText(this._body, 60, y, 260, 11, COL_DIM).htmlText = "Игрок";
            var pFameArrow:String = this._pSortKey == "fame" ? (this._pSortDir < 0 ? " v" : " ^") : "";
            var pFameHdr:Sprite = new Sprite();
            pFameHdr.graphics.beginFill(0, 0);
            pFameHdr.graphics.drawRect(0, 0, 110, 16);
            pFameHdr.graphics.endFill();
            pFameHdr.x = 280;
            pFameHdr.y = y - 2;
            pFameHdr.buttonMode = true;
            var pFameTxt:TextField = this.mkText(pFameHdr, 0, 2, 110, 11, this._pSortKey == "fame" ? COL_ACC : COL_DIM);
            pFameTxt.htmlText = "Очки славы" + pFameArrow;
            pFameHdr.addEventListener(MouseEvent.CLICK, this.makePlayerSortHandler("fame"));
            this._body.addChild(pFameHdr);
            var pPlaceArrow:String = this._pSortKey == "place" ? (this._pSortDir < 0 ? " v" : " ^") : "";
            var pPlaceHdr:Sprite = new Sprite();
            pPlaceHdr.graphics.beginFill(0, 0);
            pPlaceHdr.graphics.drawRect(0, 0, 80, 16);
            pPlaceHdr.graphics.endFill();
            pPlaceHdr.x = 400;
            pPlaceHdr.y = y - 2;
            pPlaceHdr.buttonMode = true;
            var pPlaceTxt:TextField = this.mkText(pPlaceHdr, 0, 2, 80, 11, this._pSortKey == "place" ? COL_ACC : COL_DIM);
            pPlaceTxt.htmlText = "Место" + pPlaceArrow;
            pPlaceHdr.addEventListener(MouseEvent.CLICK, this.makePlayerSortHandler("place"));
            this._body.addChild(pPlaceHdr);
            this.mkText(this._body, 490, y, 100, 11, COL_DIM).htmlText = "Боны/Золото";
            this.mkText(this._body, 590, y, 100, 11, COL_DIM).htmlText = "Командир";
            y += 16;

            var pSorted:Object = [];
            for(var pk:int = 0; pk < players.length; pk++)
            {
               pSorted.push(players[pk]);
            }
            if(this._pSortKey == "place")
            {
               pSorted.sort(function(a:Object, b:Object) : int
               {
                  var av:Number = a.place == null ? 1e9 : Number(a.place);
                  var bv:Number = b.place == null ? 1e9 : Number(b.place);
                  return (av - bv) * self._pSortDir;
               });
            }
            else
            {
               pSorted.sort(function(a:Object, b:Object) : int
               {
                  var av:Number = a.fame == null ? -1e9 : Number(a.fame);
                  var bv:Number = b.fame == null ? -1e9 : Number(b.fame);
                  return (av - bv) * self._pSortDir;
               });
            }

            var start:int = this._playerPage * this._playerPageSize;
            var end:int = Math.min(players.length, start + this._playerPageSize);
            for(var pi:int = start; pi < end; pi++)
            {
               var p:Object = pSorted[pi];
               var pIsMe:Boolean = data.my_spa_id != null && p.spa_id == data.my_spa_id;
               if(pIsMe)
               {
                  var phl:Sprite = new Sprite();
                  phl.graphics.beginFill(COL_HL);
                  phl.graphics.drawRect(6, y - 2, 1320, 20);
                  phl.graphics.endFill();
                  this._body.addChild(phl);
               }
               this.addHoverStrip(this._body, 6, y - 2, 1320, 20);
               this.mkText(this._body, 14, y, 48, 12, COL_DIM).htmlText = "" + (pi + 1);
               this.mkText(this._body, 72, y, 200, 12, pIsMe ? COL_ACC : COL_TEXT, pIsMe).htmlText =
                  p.nickname != null ? p.nickname : (p.spa_id != null ? "аккаунт " + p.spa_id : "скрыт");
               var pf:TextField = this.mkText(this._body, 280, y, 110, 12, Number(p.fame) >= 0 ? COL_POS : COL_NEG);
               pf.htmlText = this.fmt(p.fame);
               this.mkText(this._body, 400, y, 80, 12, COL_DIM).htmlText =
                  p.place != null ? this.fmt(p.place) : "-";
               this.mkText(this._body, 490, y, 100, 12, COL_DIM).htmlText = p.crystal != null ? this.fmt(p.crystal) : "-";
               if(p.is_commander == true)
               {
                  this.drawCap(this._body, 600, y + 8, 7);
               }
               else
               {
                  this.mkText(this._body, 590, y, 100, 12, COL_DIM).htmlText = "-";
               }
               y += 20;
            }
            var py:int = y + 2;
            if(totalPages > 1)
            {
               this.mkButton(this._body, 14, py, 30, 20, "<", function() : void
               {
                  if(_playerPage > 0)
                  {
                     _playerPage--;
                     if(_lastData != null)
                     {
                        renderAll(_lastData);
                     }
                  }
               });
               this.mkText(this._body, 56, py + 4, 140, 12, COL_DIM).htmlText =
                  "стр. " + (this._playerPage + 1) + " / " + totalPages;
               this.mkButton(this._body, 202, py, 30, 20, ">", function() : void
               {
                  if(_playerPage < totalPages - 1)
                  {
                     _playerPage++;
                     if(_lastData != null)
                     {
                        renderAll(_lastData);
                     }
                  }
               });
            }
            var sizes:Array = [5, 10, 25];
            for(var si:int = 0; si < sizes.length; si++)
            {
               var sz:int = sizes[si];
               var szActive:Boolean = this._playerPageSize == sz;
               this.mkButton(this._body, 290 + si * 48, py, 40, 20, "" + sz, this.makePlayerSizeHandler(sz), szActive);
            }
            y = py + 28;
         }

         // ---- battles ----
         var battles:Object = data.battles != null ? data.battles : [];
         var bTotalPages:int = Math.max(1, Math.ceil(battles.length / this._battlePageSize));
         if(this._battlePage >= bTotalPages)
         {
            this._battlePage = bTotalPages - 1;
         }
         this._sectionY["battles"] = y;
         y = this.renderSectionHeader(this._body, y, "Последние бои (" + battles.length + ")", "battles");
         if(this._open.battles)
         {
            this.mkText(this._body, 14, y, 180, 11, COL_DIM).htmlText = "Время";
            this.mkText(this._body, 204, y, 264, 11, COL_DIM).htmlText = "Состав";
            this.mkText(this._body, 480, y, 108, 11, COL_DIM).htmlText = "Противник";
            this.mkText(this._body, 600, y, 108, 11, COL_DIM).htmlText = "Результат";
            this.mkText(this._body, 720, y, 144, 11, COL_DIM).htmlText = "Очки";
            this.mkText(this._body, 876, y, 216, 11, COL_DIM).htmlText = "Карта";
            this.mkText(this._body, 1100, y, 120, 11, COL_DIM).htmlText = "ЭЛО клана";
            y += 16;

            var bStart:int = this._battlePage * this._battlePageSize;
            var bEnd:int = Math.min(battles.length, bStart + this._battlePageSize);
            for(var bi:int = bStart; bi < bEnd; bi++)
            {
               var b:Object = battles[bi];
               var res:String = b.result == "win" ? "победа" : (b.result == "loss" ? "поражение" : "ничья");
               var resCol:uint = b.result == "win" ? COL_POS : (b.result == "loss" ? COL_NEG : 0xE5C07B);
               this.addHoverStrip(this._body, 6, y - 2, 1320, 20);
               this.mkText(this._body, 14, y, 180, 12, COL_DIM).htmlText = this.fmtTimeMsk(b.time);
               this.mkText(this._body, 204, y, 264, 12, COL_TEXT).htmlText = b.commander;
               this.mkText(this._body, 480, y, 108, 12, COL_TEXT).htmlText = b.enemy;
               this.mkText(this._body, 600, y, 108, 12, resCol).htmlText = res;
               var bf:TextField = this.mkText(this._body, 720, y, 144, 12, Number(b.fame) >= 0 ? COL_POS : COL_NEG);
               bf.htmlText = this.fmt(b.fame, true);
               this.mkText(this._body, 876, y, 216, 12, COL_DIM).htmlText = b.map != null ? b.map : "";
               var bElo:Object = b.enemy_id != null && eloMap[b.enemy_id] != null ? eloMap[b.enemy_id] : null;
               this.mkText(this._body, 1100, y, 120, 12, bElo != null ? COL_ACC : COL_DIM).htmlText = bElo != null ? "" + bElo : "-";
               y += 18;
            }
            var by:int = y + 2;
            if(bTotalPages > 1)
            {
               this.mkButton(this._body, 14, by, 30, 20, "<", function() : void
               {
                  if(_battlePage > 0)
                  {
                     _battlePage--;
                     if(_lastData != null)
                     {
                        renderAll(_lastData);
                     }
                  }
               });
               this.mkText(this._body, 56, by + 4, 140, 12, COL_DIM).htmlText =
                  "стр. " + (this._battlePage + 1) + " / " + bTotalPages;
               this.mkButton(this._body, 202, by, 30, 20, ">", function() : void
               {
                  if(_battlePage < bTotalPages - 1)
                  {
                     _battlePage++;
                     if(_lastData != null)
                     {
                        renderAll(_lastData);
                     }
                  }
               });
               var bSizes:Array = [5, 10, 25];
               for(var bsi:int = 0; bsi < bSizes.length; bsi++)
               {
                  var bsz:int = bSizes[bsi];
                  var bszActive:Boolean = this._battlePageSize == bsz;
                  this.mkButton(this._body, 290 + bsi * 48, by, 40, 20, "" + bsz, this.makeBattleSizeHandler(bsz), bszActive);
               }
            }
            // строка «Показать боёв»: сколько последних боёв держать в журнале
            // (ввод + ОК или Enter -> python onSetBattlesLimit)
            var limY:int = by + (bTotalPages > 1 ? 26 : 2);
            this.mkText(this._body, 14, limY + 4, 220, 12, COL_DIM).htmlText = "Показать боёв:";
            var blInput:TextField = new TextField();
            blInput.x = 140;
            blInput.y = limY;
            blInput.width = 80;
            blInput.height = 22;
            blInput.type = TextFieldType.INPUT;
            blInput.border = true;
            blInput.background = true;
            blInput.backgroundColor = 0x10141B;
            blInput.borderColor = 0x2F6A94;
            blInput.selectable = true;
            blInput.mouseEnabled = true;
            blInput.maxChars = 5;
            blInput.restrict = "0-9";
            blInput.defaultTextFormat = new TextFormat("_sans", 12, COL_TEXT);
            blInput.text = this._battleLimitText != null ? this._battleLimitText : "60";
            blInput.addEventListener(Event.CHANGE, function(e2:Event) : void
            {
               self._battleLimitText = blInput.text;
            });
            blInput.addEventListener(KeyboardEvent.KEY_DOWN, function(e3:KeyboardEvent) : void
            {
               if(e3.keyCode == Keyboard.ENTER)
               {
                  self.applyBattleLimit();
               }
            });
            this._body.addChild(blInput);
            this.mkButton(this._body, 228, limY, 44, 22, "ОК", function() : void
            {
               self.applyBattleLimit();
            });
            var presets:Array = [100, 200, 500];
            for(var psi:int = 0; psi < presets.length; psi++)
            {
               this.mkButton(this._body, 286 + psi * 50, limY, 44, 22, "" + presets[psi], this.makeBattleLimitPresetHandler(int(presets[psi])), this._battleLimitText == "" + presets[psi]);
            }
            this.mkText(this._body, 446, limY + 4, 420, 12, COL_DIM).htmlText =
               "в журнале: " + rawB.length + "  ·  показано: " + battles.length;
            y = limY + 28;
         }

         // ---- rivals ----
         this._sectionY["rivals"] = y;
         var rvTotal:int = 0;
         for(var rb0:int = 0; rb0 < rawB.length; rb0++)
         {
            if(this.rivalRowMatch(rawB[rb0], data))
            {
               rvTotal++;
            }
         }
         y = this.renderSectionHeader(this._body, y, "Соперники (боёв: " + rvTotal + ")" + (data.elo_loading == true ? " · ЭЛО загружается..." : ""), "rivals");
         if(this._open.rivals && rawB.length > 0)
         {
            this.mkButton(this._body, 14, y, 100, 20, "Все бои", function() : void
            {
               setRivalFilter(null);
            }, _rivalFilter == null);
            var fx:int = 120;
            var lineupsF:Object = data.lineups != null ? data.lineups : [];
            for(var fi:int = 0; fi < lineupsF.length; fi++)
            {
               var fl:Object = lineupsF[fi];
               var fw:int = 22 + fl.name.length * 7;
               if(fx + fw > 1338)
               {
                  fx = 14;
                  y += 24;
               }
               this.mkButton(this._body, fx, y, fw, 20, fl.name, function(fn:String) : Function
               {
                  return function() : void
                  {
                     setRivalFilter(fn);
                  };
               }(fl.name), _rivalFilter == fl.name);
               fx += fw + 4;
            }
            y += 26;

            var perClan:Object = {};
            var perElo:Object = {};
            var totB:int = 0;
            var totW:int = 0;
            var eloSum:Number = 0;
            var eloCnt:int = 0;
            for(var ri:int = 0; ri < rawB.length; ri++)
            {
               var rr:Object = rawB[ri];
               if(!this.rivalRowMatch(rr, data))
               {
                  continue;
               }
               totB++;
               totW += rr.result == "win" ? 1 : 0;
               var rrElo:Number = rr.enemy_id != null && eloMap[rr.enemy_id] != null ? Number(eloMap[rr.enemy_id]) : NaN;
               if(!isNaN(rrElo))
               {
                  eloSum += rrElo;
                  eloCnt++;
               }
               var pc:Object = perClan[rr.enemy] != null ? perClan[rr.enemy] : {b:0, w:0, id:""};
               pc.b++;
               pc.w += rr.result == "win" ? 1 : 0;
               if(rr.enemy_id != null && rr.enemy_id != "")
               {
                  pc.id = String(rr.enemy_id);
               }
               perClan[rr.enemy] = pc;
               var eloVal:Number = rr.enemy_id != null && eloMap[rr.enemy_id] != null ? Number(eloMap[rr.enemy_id]) : NaN;
               var bucket:String = isNaN(eloVal) ? "?" : (Math.floor(eloVal / 100) * 100 + "-" + (Math.floor(eloVal / 100) * 100 + 99));
               var pe:Object = perElo[bucket] != null ? perElo[bucket] : {b:0, w:0};
               pe.b++;
               pe.w += rr.result == "win" ? 1 : 0;
               perElo[bucket] = pe;
            }

            // подвкладки: таблица кланов / группировка по ELO / выбор дня
            this.mkButton(this._body, 14, y, 150, 20, "Бои против кланов", function() : void
            {
               setRivalTab("clans");
            }, _rivalTab == "clans");
            this.mkButton(this._body, 172, y, 170, 20, "Группировка по ELO", function() : void
            {
               setRivalTab("elo");
            }, _rivalTab == "elo");
            this.mkButton(this._body, 350, y, 180, 20,
               this.dayLabelText(data, _rivalDay, "все дни"),
               this.makeDayBtnHandler(350, y + 26, "все дни", false));
            y += 26;

            var eloKeys:Array = [];
            for(var ek:String in perElo)
            {
               eloKeys.push(ek);
            }
            eloKeys.sort(function(a:String, b:String) : int
            {
               if(_eSortKey == "elo")
               {
                  if(a == "?")
                  {
                     return 1;
                  }
                  if(b == "?")
                  {
                     return -1;
                  }
                  return (int(a.split("-")[0]) - int(b.split("-")[0])) * _eSortDir;
               }
               var ea:Object = perElo[a];
               var eb:Object = perElo[b];
               var av:Number = _eSortKey == "battles" ? Number(ea.b) : (ea.b > 0 ? 100.0 * ea.w / ea.b : -1);
               var bv:Number = _eSortKey == "battles" ? Number(eb.b) : (eb.b > 0 ? 100.0 * eb.w / eb.b : -1);
               return (av - bv) * _eSortDir;
            });

            if(_rivalTab == "elo")
            {
               var ecols:Array = [{x:14, w:120, t:"Эло", k:"elo"},
                  {x:500, w:80, t:"Боёв", k:"battles"},
                  {x:620, w:100, t:"Побед %", k:"wr"}];
               for(var eci:int = 0; eci < ecols.length; eci++)
               {
                  var ec:Object = ecols[eci];
                  var eArrow:String = _eSortKey == ec.k ? (_eSortDir < 0 ? " v" : " ^") : "";
                  var eBtn:Sprite = new Sprite();
                  eBtn.graphics.beginFill(0, 0);
                  eBtn.graphics.drawRect(0, 0, ec.w, 16);
                  eBtn.graphics.endFill();
                  eBtn.x = ec.x;
                  eBtn.y = y - 2;
                  eBtn.buttonMode = true;
                  var eTxt:TextField = this.mkText(eBtn, 0, 2, ec.w, 11, _eSortKey == ec.k ? COL_ACC : COL_DIM);
                  eTxt.htmlText = ec.t + eArrow;
                  eBtn.addEventListener(MouseEvent.CLICK, this.makeEloSortHandler(ec.k));
                  this._body.addChild(eBtn);
               }
               y += 16;
               for(var ej:int = 0; ej < eloKeys.length; ej++)
               {
                  var eKey:String = eloKeys[ej];
                  var ee:Object = perElo[eKey];
                  var ewr:Number = ee.b > 0 ? 100.0 * ee.w / ee.b : 0;
                  this.addHoverStrip(this._body, 6, y - 2, 1320, 20);
                  this.mkText(this._body, 14, y, 120, 12, COL_TEXT).htmlText = eKey;
                  this.mkText(this._body, 500, y, 80, 12, COL_TEXT).htmlText = "" + ee.b;
                  this.mkText(this._body, 620, y, 100, 12, ewr >= 50 ? COL_POS : COL_NEG).htmlText = ewr.toFixed(1) + "%";
                  y += 18;
               }
            }
            else
            {
               var clanKeys:Array = [];
               for(var ck:String in perClan)
               {
                  clanKeys.push(ck);
               }
               var rcols:Array = [{x:14, w:460, t:"Противник", k:"name"},
                  {x:500, w:80, t:"Боёв", k:"battles"},
                  {x:620, w:100, t:"Побед %", k:"winrate"},
                  {x:760, w:150, t:"ЭЛО", k:"elo"}];
               for(var rci:int = 0; rci < rcols.length; rci++)
               {
                  var rc:Object = rcols[rci];
                  var rArrow:String = _rivalSortKey == rc.k ? (_rivalSortDir < 0 ? " v" : " ^") : "";
                  var rBtn:Sprite = new Sprite();
                  rBtn.graphics.beginFill(0, 0);
                  rBtn.graphics.drawRect(0, 0, rc.w, 16);
                  rBtn.graphics.endFill();
                  rBtn.x = rc.x;
                  rBtn.y = y - 2;
                  rBtn.buttonMode = true;
                  var rTxt:TextField = this.mkText(rBtn, 0, 2, rc.w, 11, _rivalSortKey == rc.k ? COL_ACC : COL_DIM);
                  rTxt.htmlText = rc.t + rArrow;
                  rBtn.addEventListener(MouseEvent.CLICK, this.makeRivalSortHandler(rc.k));
                  this._body.addChild(rBtn);
               }
               y += 16;
               clanKeys.sort(function(a:String, b:String) : int
               {
                  if(_rivalSortKey == "name")
                  {
                     return String(a).localeCompare(String(b)) * _rivalSortDir;
                  }
                  var av:Number;
                  var bv:Number;
                  if(_rivalSortKey == "elo")
                  {
                     av = perClan[a].id != "" && eloMap[perClan[a].id] != null ? Number(eloMap[perClan[a].id]) : NaN;
                     bv = perClan[b].id != "" && eloMap[perClan[b].id] != null ? Number(eloMap[perClan[b].id]) : NaN;
                  }
                  else if(_rivalSortKey == "winrate")
                  {
                     av = perClan[a].b > 0 ? 100.0 * perClan[a].w / perClan[a].b : -1;
                     bv = perClan[b].b > 0 ? 100.0 * perClan[b].w / perClan[b].b : -1;
                  }
                  else
                  {
                     av = Number(perClan[a].b);
                     bv = Number(perClan[b].b);
                  }
                  if(isNaN(av))
                  {
                     av = -1e9;
                  }
                  if(isNaN(bv))
                  {
                     bv = -1e9;
                  }
                  return (av - bv) * _rivalSortDir;
               });
               var rTotalPages:int = Math.max(1, Math.ceil(clanKeys.length / this._rivalPageSize));
               if(this._rivalPage >= rTotalPages)
               {
                  this._rivalPage = rTotalPages - 1;
               }
               var rStart:int = this._rivalPage * this._rivalPageSize;
               var rEnd:int = Math.min(clanKeys.length, rStart + this._rivalPageSize);
               for(var rj:int = rStart; rj < rEnd; rj++)
               {
                  var rKey:String = clanKeys[rj];
                  var rcc:Object = perClan[rKey];
                  var rwr:Number = rcc.b > 0 ? 100.0 * rcc.w / rcc.b : 0;
                  var rEloVal:Object = rcc.id != "" && eloMap[rcc.id] != null ? eloMap[rcc.id] : null;
                  this.addHoverStrip(this._body, 6, y - 2, 1320, 20);
                  this.mkText(this._body, 14, y, 460, 12, COL_TEXT).htmlText = rKey;
                  this.mkText(this._body, 500, y, 80, 12, COL_TEXT).htmlText = "" + rcc.b;
                  this.mkText(this._body, 620, y, 100, 12, rwr >= 50 ? COL_POS : COL_NEG).htmlText = rwr.toFixed(1) + "%";
                  this.mkText(this._body, 760, y, 150, 12, rEloVal != null ? COL_ACC : COL_DIM).htmlText = rEloVal != null ? "" + rEloVal : "-";
                  y += 18;
               }
               var rpy:int = y + 2;
               if(rTotalPages > 1)
               {
                  this.mkButton(this._body, 14, rpy, 30, 20, "<", function() : void
                  {
                     if(_rivalPage > 0)
                     {
                        _rivalPage--;
                        if(_lastData != null)
                        {
                           renderAll(_lastData);
                        }
                     }
                  });
                  this.mkText(this._body, 56, rpy + 4, 140, 12, COL_DIM).htmlText =
                     "стр. " + (this._rivalPage + 1) + " / " + rTotalPages;
                  this.mkButton(this._body, 202, rpy, 30, 20, ">", function() : void
                  {
                     if(_rivalPage < rTotalPages - 1)
                     {
                        _rivalPage++;
                        if(_lastData != null)
                        {
                           renderAll(_lastData);
                        }
                     }
                  });
               }
               var rSizes:Array = [5, 10, 25];
               for(var rsi:int = 0; rsi < rSizes.length; rsi++)
               {
                  var rsz:int = rSizes[rsi];
                  this.mkButton(this._body, 290 + rsi * 48, rpy, 40, 20, "" + rsz, this.makeRivalSizeHandler(rsz), this._rivalPageSize == rsz);
               }
               y = rpy + 28;
            }
            var totRow:TextField = this.mkText(this._body, 14, y, 700, 12, COL_ACC, true);
            var avgEloTxt:String = eloCnt > 0 ? "" + Math.round(eloSum / eloCnt) : "-";
            totRow.htmlText = "Всего: " + totB + " боёв · " + (100.0 * totW / Math.max(1, totB)).toFixed(1) + "%" +
               "  ·  ср. ЭЛО: " + avgEloTxt;
            y += 22;
         }

         // ---- clans top (current sprint) ----
         var clansTop:Object = data.clans_top != null ? data.clans_top : [];
         this._sectionY["clans_top"] = y;
         this._sectionY["clans"] = y;
         y = this.renderSectionHeader(this._body, y, "Топ кланов события (" + clansTop.length + ")", "clans");
         if(this._open.clans)
         {
            this.mkText(this._body, 14, y, 48, 11, COL_DIM).htmlText = "#";
            this.mkText(this._body, 72, y, 264, 11, COL_DIM).htmlText = "Клан";
            this.mkText(this._body, 396, y, 160, 11, COL_DIM).htmlText = "Очки славы";
            this.mkText(this._body, 552, y, 180, 11, COL_DIM).htmlText = "Награда";
            y += 16;
            for(var ti:int = 0; ti < clansTop.length; ti++)
            {
               var ct:Object = clansTop[ti];
               var ctIsMe:Boolean = data.clan_card != null && data.clan_card.tag == ct.tag;
               if(ctIsMe)
               {
                  var chl:Sprite = new Sprite();
                  chl.graphics.beginFill(COL_HL);
                  chl.graphics.drawRect(6, y - 2, 1320, 20);
                  chl.graphics.endFill();
                  this._body.addChild(chl);
               }
               this.addHoverStrip(this._body, 6, y - 2, 1320, 20);
               this.mkText(this._body, 14, y, 48, 12, COL_DIM).htmlText = "" + ct.place;
               this.mkText(this._body, 72, y, 264, 12, ctIsMe ? COL_ACC : COL_TEXT, ctIsMe).htmlText =
                  "[" + ct.tag + "] " + ct.name;
               var cf:TextField = this.mkText(this._body, 360, y, 180, 12, COL_TEXT);
               cf.htmlText = this.fmt(ct.fame);
               var rw:String = "";
               if(ct.gold != null)
               {
                  rw = this.fmt(ct.gold) + " голды";
               }
               if(ct.mult != null)
               {
                  rw += (rw.length > 0 ? " · " : "") + "x" + ct.mult;
               }
               this.mkText(this._body, 552, y, 360, 12, COL_DIM).htmlText = rw.length > 0 ? rw : "-";
               y += 20;
            }
            y += 6;
         }

         // ---- season ----
         var seasonTop:Object = data.season_top != null ? data.season_top : [];
         var seasonTitle:String = "Сезон (топ-" + seasonTop.length + ")";
         if(data.my_season_place != null)
         {
            seasonTitle += "  ·  наше место #" + data.my_season_place;
         }
         this._sectionY["season"] = y;
         if(seasonTop.length > 0)
         y = this.renderSectionHeader(this._body, y, seasonTitle, "season");
         if(this._open.season)
         {
            this.mkText(this._body, 14, y, 40, 11, COL_DIM).htmlText = "#";
            this.mkText(this._body, 72, y, 264, 11, COL_DIM).htmlText = "Клан";
            this.mkText(this._body, 396, y, 180, 11, COL_DIM).htmlText = "Очки за сезон";
            this.mkText(this._body, 552, y, 240, 11, COL_DIM).htmlText = "Награды";
            y += 16;
            for(var si2:int = 0; si2 < seasonTop.length; si2++)
            {
               var st:Object = seasonTop[si2];
               var stIsMe:Boolean = data.clan_card != null && data.clan_card.tag == st.tag;
               if(stIsMe)
               {
                  var shl:Sprite = new Sprite();
                  shl.graphics.beginFill(COL_HL);
                  shl.graphics.drawRect(6, y - 2, 1320, 20);
                  shl.graphics.endFill();
                  this._body.addChild(shl);
               }
               this.mkText(this._body, 14, y, 40, 12, COL_DIM).htmlText = "" + st.place;
               this.mkText(this._body, 72, y, 264, 12, stIsMe ? COL_ACC : COL_TEXT, stIsMe).htmlText =
                  "[" + st.tag + "] " + st.name;
               var sf:TextField = this.mkText(this._body, 396, y, 180, 12, COL_TEXT);
               sf.htmlText = this.fmt(st.points);
               var sr:String = "";
               if(st.medal != null)
               {
                  sr += "медаль ур." + st.medal;
               }
               if(st.level != null)
               {
                  sr += (sr.length > 0 ? " · " : "") + "стиль ур." + st.level;
               }
               this.mkText(this._body, 552, y, 360, 12, COL_DIM).htmlText = sr.length > 0 ? sr : "-";
               y += 20;
            }
            y += 6;
         }

         // ---- clan card ----
         var cc:Object = data.clan_card != null ? data.clan_card : {};
         var ccTitle:String = "Клан" + (cc.tag != null ? " [" + cc.tag + "]" : "");
         this._sectionY["clan"] = y;
         if(cc.tag != null)
         y = this.renderSectionHeader(this._body, y, ccTitle, "clan");
         if(this._open.clan)
         {
            var info2:TextField = this.mkText(this._body, 14, y, 1100, 12, COL_TEXT);
            info2.htmlText = "Казна: " + this.fmt(cc.treasury) +
               "   ·   Промресурс склада: " + this.fmt(cc.industrial_resource);
            y += 22;
            var elo:Object = cc.elo != null ? cc.elo : [];
            this.mkText(this._body, 14, y, 120, 11, COL_DIM).htmlText = "Уровень";
            this.mkText(this._body, 130, y, 120, 11, COL_DIM).htmlText = "ELO";
            this.mkText(this._body, 240, y, 120, 11, COL_DIM).htmlText = "Место";
            this.mkText(this._body, 350, y, 150, 11, COL_DIM).htmlText = "Боёв";
            y += 16;
            for(var ei:int = 0; ei < elo.length; ei++)
            {
               var e:Object = elo[ei];
               this.mkText(this._body, 14, y, 120, 12, COL_TEXT).htmlText = "уровень " + e.vehicle_level;
               this.mkText(this._body, 130, y, 120, 12, COL_ACC).htmlText = "" + e.elo;
               this.mkText(this._body, 240, y, 120, 12, COL_TEXT).htmlText =
                  e.position != null ? "" + e.position : "-";
               this.mkText(this._body, 350, y, 150, 12, COL_DIM).htmlText = "" + e.battles_count;
               y += 18;
            }
            y += 6;
         }

         // ---- history (sprints comparison) ----
         var hist:Object = data.history != null ? data.history : null;
         var histSprints:Object = hist != null && hist.sprints != null ? hist.sprints : [];
         var histRows:Object = hist != null && hist.rows != null ? hist.rows : [];
         this._sectionY["history"] = y;
         y = this.renderSectionHeader(this._body, y, "История спринтов (" + histSprints.length + ")", "history");
         if(this._open.history && histSprints.length > 0 && histRows.length > 0)
         {
            var hNameW:int = 240;
            var hColW:int = Math.max(90, Math.min(200, Math.floor((1320 - hNameW) / histSprints.length)));
            this.mkText(this._body, 14, y, hNameW - 6, 11, COL_DIM).htmlText = "Состав";
            for(var hsi:int = 0; hsi < histSprints.length; hsi++)
            {
               var hsp:Object = histSprints[hsi];
               var hLbl:String = "#" + hsp.number + (hsp.name != null && hsp.name != "" ? " " + hsp.name : "");
               if(hLbl.length > Math.floor(hColW / 6))
               {
                  hLbl = hLbl.substr(0, Math.floor(hColW / 6));
               }
               this.mkText(this._body, hNameW + hsi * hColW, y, hColW - 4, 10, COL_DIM).htmlText = hLbl;
            }
            y += 14;
            for(var hri:int = 0; hri < histRows.length; hri++)
            {
               var hr:Object = histRows[hri];
               this.addHoverStrip(this._body, 6, y - 2, 1320, 18);
               this.mkText(this._body, 14, y, hNameW - 6, 12, COL_TEXT).htmlText = hr.name;
               for(var hci:int = 0; hci < histSprints.length; hci++)
               {
                  var hc:Object = hr.cells != null && hr.cells[hci] != null ? hr.cells[hci] : null;
                  var hTxt:String = "-";
                  var hCellCol:uint = 0x3A414D;
                  if(hc != null)
                  {
                     hTxt = this.fmt(hc.fame);
                     if(hColW >= 120 && hc.winrate != null)
                     {
                        hTxt += " · " + hc.winrate + "%";
                     }
                     hCellCol = Number(hc.fame) >= 0 ? COL_POS : COL_NEG;
                  }
                  this.mkText(this._body, hNameW + hci * hColW, y, hColW - 4, 12, hCellCol).htmlText = hTxt;
               }
               y += 18;
            }
            y += 6;
         }

         return y;
      }

      private function makeBattleSizeHandler(sz:int) : Function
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

      private var _pSortKey:String = "fame";
      private var _pSortDir:int = -1;

      private function makePlayerSortHandler(k:String) : Function
      {
         var self:SHPointsPanel = this;
         return function(e:MouseEvent) : void
         {
            if(self._pSortKey == k)
            {
               self._pSortDir = -self._pSortDir;
            }
            else
            {
               self._pSortKey = k;
               self._pSortDir = k == "place" ? 1 : -1;
            }
            self._playerPage = 0;
            if(self._lastData != null)
            {
               self._keepScroll = true;
               self.renderAll(self._lastData);
            }
         };
      }

      private function makeRowRmbHandler(name:String, rowY:int) : Function
      {
         var self:SHPointsPanel = this;
         return function(e:MouseEvent) : void
         {
            if(self.onDebugPing != null)
            {
               self.onDebugPing("rightclick " + name);
            }
            self.rowClick(name, e.localX + 6, e.localY + rowY - 2);
         };
      }

      private function makeMenuBtnHandler(name:String, btn:Sprite) : Function
      {
         var self:SHPointsPanel = this;
         return function(e:MouseEvent) : void
         {
            self.rowClick(name, btn.x - 150, btn.y - 34);
         };
      }

      private function makeSortHandler(k:String) : Function
      {
         var self:SHPointsPanel = this;
         return function(e:MouseEvent) : void
         {
            if(self._sortKey == k)
            {
               self._sortDir = -self._sortDir;
            }
            else
            {
               self._sortKey = k;
               self._sortDir = -1;
            }
            if(self._lastData != null)
            {
               self._keepScroll = true;
               self.renderAll(self._lastData);
            }
         };
      }

      private function makePlayerSizeHandler(sz:int) : Function
      {
         var self:SHPointsPanel = this;
         return function() : void
         {
            self._playerPageSize = sz;
            self._playerPage = 0;
            if(self._lastData != null)
            {
               self.renderAll(self._lastData);
            }
         };
      }

      public function as_setStatus(status:String, error:String) : void
      {
      }
   }
}
