package me.poliroid.modsList.interfaces.impl
{
   import me.poliroid.modsList.data.ModsListModsVO;
   import me.poliroid.modsList.data.ModsListStaticDataVO;
   import net.wg.data.constants.Errors;
   import net.wg.data.constants.Linkages;
   import net.wg.infrastructure.base.SmartPopOverView;
   import net.wg.infrastructure.exceptions.AbstractException;
   
   public class ModsListPopoverMeta extends SmartPopOverView
   {
      public var invokeModification:Function;
      
      public var getModsList:Function;
      
      public function ModsListPopoverMeta()
      {
         super();
      }
      
      public function get wrapperLinkage() : String
      {
         return Linkages.SMART_POPOVER;
      }
      
      public function invokeModificationS(param1:Number) : void
      {
         App.utils.asserter.assertNotNull(this.invokeModification,"invokeModification" + Errors.CANT_NULL);
         this.invokeModification(param1);
      }
      
      public function getModsListS() : void
      {
         App.utils.asserter.assertNotNull(this.getModsList,"getModsList" + Errors.CANT_NULL);
         this.getModsList();
      }
      
      final public function as_setStaticData(param1:Object) : void
      {
         this.setStaticData(new ModsListStaticDataVO(param1));
      }
      
      final public function as_setModsData(param1:Object) : void
      {
         var _loc2_:ModsListModsVO = new ModsListModsVO(param1);
         this.setModsData(_loc2_);
         _loc2_.dispose();
      }
      
      protected function setStaticData(param1:ModsListStaticDataVO) : void
      {
         var _loc2_:String = "as_setStaticData" + Errors.ABSTRACT_INVOKE;
         DebugUtils.LOG_ERROR(_loc2_);
         throw new AbstractException(_loc2_);
      }
      
      protected function setModsData(param1:ModsListModsVO) : void
      {
         var _loc2_:String = "as_setModsData" + Errors.ABSTRACT_INVOKE;
         DebugUtils.LOG_ERROR(_loc2_);
         throw new AbstractException(_loc2_);
      }
   }
}

