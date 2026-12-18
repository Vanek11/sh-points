package me.poliroid.modsList
{
   import me.poliroid.modsList.data.ModsListItemRendererVO;
   import me.poliroid.modsList.data.ModsListModsVO;
   import me.poliroid.modsList.data.ModsListStaticDataVO;
   import me.poliroid.modsList.interfaces.IModsListPopoverMeta;
   import me.poliroid.modsList.interfaces.impl.ModsListPopoverMeta;
   import net.wg.gui.components.controls.ScrollBar;
   import net.wg.gui.components.popovers.PopOver;
   import scaleform.clik.constants.InvalidationType;
   import scaleform.clik.controls.ScrollingList;
   import scaleform.clik.data.DataProvider;
   import scaleform.clik.events.ListEvent;
   
   public class ModsListPopover extends ModsListPopoverMeta implements IModsListPopoverMeta
   {
      private static const RENDERER_HEIGHT:int = 75;
      
      private static const BOTTOM_OFFSET:int = 10;
      
      private static const MAX_ITEMS_IN_LIST:int = 8;
      
      public var modsList:ScrollingList = null;
      
      public var scrollBar:ScrollBar = null;
      
      public function ModsListPopover()
      {
         super();
      }
      
      override protected function onDispose() : void
      {
         this.modsList.removeEventListener(ListEvent.ITEM_CLICK,this.handleModsListItemClick);
         super.onDispose();
      }
      
      override protected function configUI() : void
      {
         super.configUI();
         this.modsList.addEventListener(ListEvent.ITEM_CLICK,this.handleModsListItemClick);
         getModsListS();
      }
      
      override protected function draw() : void
      {
         var _loc1_:int = 0;
         var _loc2_:int = 0;
         super.draw();
         if(isInvalid(InvalidationType.DATA))
         {
            _loc2_ = int(this.modsList.dataProvider.length);
            if(_loc2_ > MAX_ITEMS_IN_LIST)
            {
               this.scrollBar.visible = true;
               _loc1_ = MAX_ITEMS_IN_LIST * RENDERER_HEIGHT;
            }
            else
            {
               this.scrollBar.visible = false;
               _loc1_ = _loc2_ * RENDERER_HEIGHT;
            }
            this.modsList.validateNow();
            this.modsList.rowCount = _loc2_;
            this.modsList.height = _loc1_;
            height = _loc1_ + BOTTOM_OFFSET;
         }
      }
      
      override protected function setStaticData(param1:ModsListStaticDataVO) : void
      {
         var _loc2_:PopOver = PopOver(wrapper);
         _loc2_.title = param1.titleLabel;
         _loc2_.isCloseBtnVisible = param1.closeButtonVisible;
      }
      
      override protected function setModsData(param1:ModsListModsVO) : void
      {
         this.modsList.dataProvider = new DataProvider(param1.modsList);
         invalidateData();
      }
      
      private function handleModsListItemClick(param1:ListEvent) : void
      {
         var _loc2_:Number = (param1.itemData as ModsListItemRendererVO).id;
         invokeModificationS(_loc2_);
         App.popoverMgr.hide();
      }
   }
}

