package me.poliroid.modsList
{
   import flash.display.DisplayObject;
   import flash.display.MovieClip;
   import me.poliroid.modsList.controls.ModsListBlinkingButton;
   import me.poliroid.modsList.data.ModsListStaticDataVO;
   import me.poliroid.modsList.interfaces.IModsListButtonMeta;
   import me.poliroid.modsList.interfaces.impl.ModsListButtonMeta;
   import net.wg.app.iml.base.StageResizeEvent;
   import net.wg.data.Aliases;
   import net.wg.data.constants.generated.LAYER_NAMES;
   import net.wg.gui.components.containers.MainViewContainer;
   import net.wg.gui.lobby.LobbyPage;
   import net.wg.gui.lobby.messengerBar.MessengerBar;
   import net.wg.gui.login.impl.LoginPage;
   import net.wg.infrastructure.events.LifeCycleEvent;
   import net.wg.infrastructure.events.LoaderEvent;
   import net.wg.infrastructure.interfaces.IDisplayObject;
   import net.wg.infrastructure.interfaces.IManagedContent;
   import net.wg.infrastructure.interfaces.ISimpleManagedContainer;
   import net.wg.infrastructure.interfaces.IView;
   import net.wg.infrastructure.managers.impl.ContainerManagerBase;
   import scaleform.clik.constants.InvalidationType;
   import scaleform.clik.events.ButtonEvent;
   import scaleform.clik.utils.Constraints;
   
   public class ModsListButton extends ModsListButtonMeta implements IModsListButtonMeta
   {
      private static const BUTTON_LOGIN_BOTTOM_MARGIN:int = 40;
      
      private static const BUTTON_LOGIN_RIGHT_MARGIN:int = 80;
      
      private static const BUTTON_LOBBY_TOP_MARGIN:int = 9;
      
      private static const BUTTON_LOBBY_GAP:int = 5;
      
      private static const POPOVER_ALIAS:String = "ModsListApiPopover";
      
      private static const INVALIDATE_ALIASES:Array = [Aliases.LOGIN,Aliases.LOBBY,Aliases.LOBBY_HANGAR,Aliases.LOBBY_TRAINING_ROOM];
      
      public var modsButton:ModsListBlinkingButton = null;
      
      public var messengerBar:MessengerBar = null;
      
      public var isInLobby:Boolean = false;
      
      private var _buttonLinkage:String = "WoTModsListBlinkingButtonUI";
      
      private var _tooltip:String = "";
      
      private var _blinking:Boolean = false;
      
      public function ModsListButton()
      {
         super();
      }
      
      override protected function configUI() : void
      {
         var _loc2_:int = 0;
         var _loc3_:int = 0;
         var _loc4_:IManagedContent = null;
         var _loc5_:IView = null;
         super.configUI();
         var _loc1_:MainViewContainer = this._getContainer(LAYER_NAMES.VIEWS) as MainViewContainer;
         if(_loc1_ != null)
         {
            _loc2_ = int(_loc1_.numChildren);
            _loc3_ = 0;
            while(_loc3_ < _loc2_)
            {
               _loc5_ = _loc1_.getChildAt(_loc3_) as IView;
               if(_loc5_ != null)
               {
                  this.processView(_loc5_);
               }
               _loc3_++;
            }
            _loc4_ = _loc1_.getTopmostView();
            if(_loc4_ != null)
            {
               _loc1_.setFocusedView(_loc4_);
            }
         }
         App.instance.stage.addEventListener(StageResizeEvent.STAGE_RESIZE,this.onStageResize);
         (App.containerMgr as ContainerManagerBase).loader.addEventListener(LoaderEvent.VIEW_LOADED,this.onViewLoaded,false,0,true);
      }
      
      override protected function onDispose() : void
      {
         this.buttonDestroy();
         this.messengerBar = null;
         (App.containerMgr as ContainerManagerBase).loader.removeEventListener(LoaderEvent.VIEW_LOADED,this.onViewLoaded);
         App.instance.stage.removeEventListener(StageResizeEvent.STAGE_RESIZE,this.onStageResize);
         super.onDispose();
      }
      
      override protected function draw() : void
      {
         super.draw();
         if(Boolean(isInvalid(InvalidationType.SIZE)) && Boolean(this.modsButton))
         {
            if(this.isInLobby)
            {
               if(this.messengerBar)
               {
                  this.fixRightSideBtnsOrder();
                  this.messengerBar["updateChannelCarouselWidth"]();
               }
            }
            else
            {
               this.modsButton.x = App.appWidth - BUTTON_LOGIN_RIGHT_MARGIN;
               this.modsButton.y = App.appHeight - BUTTON_LOGIN_BOTTOM_MARGIN;
            }
         }
         if(Boolean(isInvalid(InvalidationType.DATA)) && Boolean(this.modsButton))
         {
            this.modsButton.tooltip = this._tooltip;
            this.modsButton.blinking = this._blinking;
         }
      }
      
      override protected function nextFrameAfterPopulateHandler() : void
      {
         super.nextFrameAfterPopulateHandler();
         this.addAsChildToApp();
      }
      
      public function addAsChildToApp() : void
      {
         if(parent != App.instance)
         {
            (App.instance as MovieClip).addChild(this);
         }
      }
      
      private function _getContainer(param1:String) : ISimpleManagedContainer
      {
         return App.containerMgr.getContainer(LAYER_NAMES.LAYER_ORDER.indexOf(param1));
      }
      
      private function onStageResize(param1:StageResizeEvent) : void
      {
         invalidateSize();
         validateNow();
      }
      
      private function onViewLoaded(param1:LoaderEvent) : void
      {
         var _loc2_:IView = param1.view as IView;
         this.processView(_loc2_);
      }
      
      private function processView(param1:IView) : void
      {
         var _loc2_:String = param1.as_config.alias;
         if(_loc2_ == Aliases.LOGIN)
         {
            this.isInLobby = false;
            this.buttonCreate();
            (param1 as LoginPage).addChild(DisplayObject(this.modsButton));
         }
         if(_loc2_ == Aliases.LOBBY)
         {
            this.addAsChildToApp();
            this.isInLobby = true;
            this.messengerBar = (param1 as LobbyPage).messengerBar as MessengerBar;
            this.buttonCreate();
            this.modsButton.y = BUTTON_LOBBY_TOP_MARGIN;
            this.messengerBar.addChild(DisplayObject(this.modsButton));
            this.messengerBar.constraints.addElement("modsButton",DisplayObject(this.modsButton),Constraints.RIGHT);
            this.messengerBar.addEventListener(LifeCycleEvent.ON_AFTER_POPULATE,this.handleMessangerBarPopulate);
            this.messengerBar.addEventListener(LifeCycleEvent.ON_BEFORE_DISPOSE,this.handleMessangerBarDispose);
         }
         if(INVALIDATE_ALIASES.indexOf(_loc2_) >= 0)
         {
            invalidateSize();
         }
      }
      
      private function handleModsButtonClick(param1:ButtonEvent) : void
      {
         onButtonClickS(this.isInLobby);
         this._blinking = false;
         invalidateData();
         App.toolTipMgr.hide();
         App.popoverMgr.show(this.modsButton,POPOVER_ALIAS);
      }
      
      private function handleMessangerBarPopulate() : void
      {
         this.fixRightSideBtnsOrder();
         App.utils.scheduler.scheduleOnNextFrame(this.fixRightSideBtnsOrder);
      }
      
      private function handleMessangerBarDispose() : void
      {
         this.messengerBar = null;
      }
      
      private function buttonCreate() : void
      {
         this.buttonDestroy();
         this.modsButton = App.utils.classFactory.getComponent(this._buttonLinkage,ModsListBlinkingButton);
         this.modsButton.addEventListener(ButtonEvent.CLICK,this.handleModsButtonClick);
         invalidateData();
         invalidateSize();
      }
      
      private function buttonDestroy() : void
      {
         if(this.modsButton)
         {
            if(this.modsButton.parent)
            {
               this.modsButton.parent.removeChild(this.modsButton);
            }
            this.modsButton.removeEventListener(ButtonEvent.CLICK,this.handleModsButtonClick);
            if(!this.modsButton.isDisposed())
            {
               this.modsButton.dispose();
            }
         }
         this.modsButton = null;
      }
      
      override protected function setStaticData(param1:ModsListStaticDataVO) : void
      {
         this._buttonLinkage = param1.buttonLinkage;
         this._tooltip = param1.descriptionLabel;
         invalidateData();
      }
      
      private function fixRightSideBtnsOrder() : void
      {
         if(!this.messengerBar || !this.modsButton)
         {
            return;
         }
         var _loc1_:Vector.<IDisplayObject> = this.messengerBar["_rightSideBtnsOrder"];
         if(Boolean(_loc1_) && _loc1_.indexOf(this.modsButton) == -1)
         {
            _loc1_.splice(1,0,this.modsButton);
         }
      }
      
      override protected function buttonBlinking() : void
      {
         this._blinking = true;
         invalidateData();
      }
   }
}

