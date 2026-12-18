package
{
   import flash.display.Sprite;
   import flash.display.StageAlign;
   import flash.display.StageScaleMode;
   import flash.events.KeyboardEvent;
   import flash.events.MouseEvent;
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

      private var _bg:Sprite = null;
      private var _header:Sprite = null;
      private var _body:Sprite = null;
      private var _rootBox:Sprite = null;
      private var _menu:Sprite = null;
      private var _thumb:Sprite = null;

      private var _lastData:Object = null;
      private var _open:Object = {lineups:true, players:true, battles:true, clans:false, season:false, clan:false, matrix:false, rivals:false};
      private var _rivalFilter:String = null;
      private var _rivalTab:String = "clans";
      private var _rivalPage:int = 0;
      private var _rivalPageSize:int = 10;
      private var _rivalSortKey:String = "battles";
      private var _rivalSortDir:int = -1;
      private var _eSortKey:String = "elo";
      private var _eSortDir:int = 1;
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
         if(unix == null)
         {
            return "";
         }
         var d:Date = new Date(Number(unix) * 1000);
         var dd:String = d.getDate() < 10 ? "0" + d.getDate() : "" + d.getDate();
         var mm:String = d.getMonth() + 1 < 10 ? "0" + (d.getMonth() + 1) : "" + (d.getMonth() + 1);
         return dd + "." + mm + "." + d.getFullYear();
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
         track.mouseEnabled = false;
         this._rootBox.addChild(track);
         this._thumb = new Sprite();
         this._thumb.graphics.beginFill(0x2F6A94);
         this._thumb.graphics.drawRoundRect(0, 0, 6, 120, 3, 3);
         this._thumb.graphics.endFill();
         this._thumb.x = 1334;
         this._thumb.y = BODY_Y;
         this._thumb.mouseEnabled = false;
         this._thumb.visible = false;
         this._rootBox.addChild(this._thumb);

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

      private function onSelfDown(e:MouseEvent) : void
      {
         if(parent != null && parent.numChildren > 1)
         {
            parent.setChildIndex(this, parent.numChildren - 1);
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

      private function menuItem(menu:Sprite, y:int, label:String, handler:Function) : void
      {
         var row:Sprite = new Sprite();
         row.graphics.beginFill(0, 0);
         row.graphics.drawRect(0, 0, 296, 22);
         row.graphics.endFill();
         row.y = y;
         row.buttonMode = true;
         row.mouseChildren = false;
         var t:TextField = this.mkText(row, 10, 4, 280, 12, 0xBFE3FF);
         t.htmlText = label;
         row.addEventListener(MouseEvent.ROLL_OVER, function(e:MouseEvent) : void
         {
            row.graphics.clear();
            row.graphics.beginFill(0x1E4B6B);
            row.graphics.drawRect(0, 0, 296, 22);
            row.graphics.endFill();
         });
         row.addEventListener(MouseEvent.ROLL_OUT, function(e:MouseEvent) : void
         {
            row.graphics.clear();
            row.graphics.beginFill(0, 0);
            row.graphics.drawRect(0, 0, 296, 22);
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
         menu.y = BODY_Y + Math.min(Math.max(4, sy), BODY_H - h - 6) - this._scrollY;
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
         menu.y = BODY_Y + Math.min(Math.max(4, sy), BODY_H - 104) - this._scrollY;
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

      private function renderAll(data:Object) : void
      {
         if(this._body == null)
         {
            return;
         }
         var self:SHPointsPanel = this;
         var savedY:Number = this._scrollY;
         var hadContent:Boolean = this._contentBottom > 0;
         while(this._body.numChildren > 0)
         {
            this._body.removeChildAt(0);
         }
         this.hideMenu();
         this._scrollY = this._keepScroll && hadContent ? savedY : 0;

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
            var cols:Array = [
               {x:14, w:290, t:"Командир", k:"name"},
               {x:324, w:80, t:"Боёв", k:"battles"},
               {x:420, w:80, t:"%", k:"winrate"},
               {x:516, w:140, t:"Очки", k:"fame"},
               {x:672, w:110, t:"Ср/бой", k:"avg"},
               {x:792, w:110, t:"Доля", k:"share"},
               {x:912, w:130, t:"Посл. прайм", k:"last"}];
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
                  hBtn.addEventListener(MouseEvent.CLICK, this.makeSortHandler(c.k));
                  this._body.addChild(hBtn);
               }
            }
            y += 16;
            var sorted:Object = [];
            for(var li:int = 0; li < lineups.length; li++)
            {
               sorted.push(lineups[li]);
            }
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
               this.mkText(this._body, cols[1].x, y, cols[1].w, 12, COL_TEXT).htmlText = "" + l.battles;
               this.mkText(this._body, cols[2].x, y, cols[2].w, 12, COL_TEXT).htmlText =
                  (l.winrate != null ? l.winrate + "%" : "-");
               var fameTf:TextField = this.mkText(this._body, cols[3].x, y, cols[3].w, 12, Number(l.fame) >= 0 ? COL_POS : COL_NEG, true);
               fameTf.htmlText = this.fmt(l.fame);
               this.mkText(this._body, cols[4].x, y, cols[4].w, 12, COL_TEXT).htmlText = this.fmt(l.avg, true);
               this.mkText(this._body, cols[5].x, y, cols[5].w, 12, COL_TEXT).htmlText =
                  (l.share != null ? l.share + "%" : "-");
               this.mkText(this._body, cols[6].x, y, cols[6].w, 12, COL_TEXT).htmlText =
                  (l.last_fame != null ? this.fmt(l.last_fame, true) : "-");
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
            y += 6;
         }

         // ---- matrix (prime x lineup) ----
         var keys:Object = data.keys != null ? data.keys : [];
         this._sectionY["matrix"] = y;
         y = this.renderSectionHeader(this._body, y, "Матрица праймов (праймов: " + keys.length + ", составов: " + lineups.length + ")", "matrix");
         if(this._open.matrix && lineups.length > 0 && keys.length > 0)
         {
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
               var primeSum:Number = 0;
               for(var lj:int = 0; lj < mCount; lj++)
               {
                  var lc:Object = lineups[lj];
                  var val:Object = lc.fame_by_key != null ? lc.fame_by_key[kObj.key] : null;
                  if(val != null)
                  {
                     primeSum = primeSum + Number(val);
                  }
                  var cell:TextField = this.mkText(this._body, nameW + lj * colW, y, colW - 4, 11, val == null ? 0x3A414D : (Number(val) >= 0 ? COL_POS : COL_NEG));
                  cell.htmlText = val == null ? "·" : this.fmt(val, true);
               }
               var ps:TextField = this.mkText(this._body, nameW - 62, y, 60, 11, COL_DIM);
               ps.htmlText = this.fmt(primeSum, true);
               y += 17;
            }
            var thl:TextField = this.mkText(this._body, 14, y, nameW - 6, 11, COL_ACC, true);
            thl.htmlText = "Σ составу";
            for(var tj:int = 0; tj < mCount; tj++)
            {
               var tl:Object = lineups[tj];
               var tIsMe:Boolean = tl.name == data.my_commander || (tl.members != null && tl.members.indexOf(data.my_commander) >= 0);
               var ttf:TextField = this.mkText(this._body, nameW + tj * colW, y, colW - 4, 11, tIsMe ? 0xFFD700 : COL_ACC, true);
               ttf.htmlText = this.fmt(tl.fame, true);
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
                  return (Number(a.place) - Number(b.place)) * self._pSortDir;
               });
            }
            else
            {
               pSorted.sort(function(a:Object, b:Object) : int
               {
                  return (Number(a.fame) - Number(b.fame)) * self._pSortDir;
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
                  p.nickname != null ? p.nickname : "?";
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
            y += 16;

            var bStart:int = this._battlePage * this._battlePageSize;
            var bEnd:int = Math.min(battles.length, bStart + this._battlePageSize);
            for(var bi:int = bStart; bi < bEnd; bi++)
            {
               var b:Object = battles[bi];
               var res:String = b.result == "win" ? "победа" : (b.result == "loss" ? "поражение" : "ничья");
               var resCol:uint = b.result == "win" ? COL_POS : (b.result == "loss" ? COL_NEG : 0xE5C07B);
               this.addHoverStrip(this._body, 6, y - 2, 1320, 20);
               this.mkText(this._body, 14, y, 180, 12, COL_DIM).htmlText = this.fmtTime(b.time);
               this.mkText(this._body, 204, y, 264, 12, COL_TEXT).htmlText = b.commander;
               this.mkText(this._body, 480, y, 108, 12, COL_TEXT).htmlText = b.enemy;
               this.mkText(this._body, 600, y, 108, 12, resCol).htmlText = res;
               var bf:TextField = this.mkText(this._body, 720, y, 144, 12, Number(b.fame) >= 0 ? COL_POS : COL_NEG);
               bf.htmlText = this.fmt(b.fame, true);
               this.mkText(this._body, 876, y, 216, 12, COL_DIM).htmlText = b.map != null ? b.map : "";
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
            y = by + 28;
         }

         // ---- rivals ----
         var rawB:Object = data.raw_battles != null ? data.raw_battles : [];
         var eloMap:Object = data.elo_by_clan != null ? data.elo_by_clan : {};
         this._sectionY["rivals"] = y;
         var rvTotal:int = 0;
         for(var rb0:int = 0; rb0 < rawB.length; rb0++)
         {
            if(this.rivalMatch(rawB[rb0], data, _rivalFilter))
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
            for(var ri:int = 0; ri < rawB.length; ri++)
            {
               var rr:Object = rawB[ri];
               if(!this.rivalMatch(rr, data, _rivalFilter))
               {
                  continue;
               }
               totB++;
               totW += rr.result == "win" ? 1 : 0;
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

            // подвкладки: таблица кланов / группировка по ELO
            this.mkButton(this._body, 14, y, 150, 20, "Бои против кланов", function() : void
            {
               setRivalTab("clans");
            }, _rivalTab == "clans");
            this.mkButton(this._body, 172, y, 170, 20, "Группировка по ELO", function() : void
            {
               setRivalTab("elo");
            }, _rivalTab == "elo");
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
            var totRow:TextField = this.mkText(this._body, 14, y, 500, 12, COL_ACC, true);
            totRow.htmlText = "Всего: " + totB + " боёв · " + (100.0 * totW / Math.max(1, totB)).toFixed(1) + "%";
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

         this._contentBottom = y + 10;
         var maxScroll:Number = Math.max(0, this._contentBottom - BODY_H);
         this._scrollY = Math.min(this._scrollY, maxScroll);
         this._keepScroll = true;
         this.applyScroll();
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
