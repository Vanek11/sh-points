package me.poliroid.modsList.interfaces.impl
{
   import me.poliroid.modsList.data.ModsListStaticDataVO;
   import net.wg.data.constants.Errors;
   import net.wg.infrastructure.base.AbstractView;
   import net.wg.infrastructure.exceptions.AbstractException;
   
   public class ModsListButtonMeta extends AbstractView
   {
      public var onButtonClick:Function;
      
      public function ModsListButtonMeta()
      {
         super();
      }
      
      public function onButtonClickS(param1:Boolean) : void
      {
         App.utils.asserter.assertNotNull(this.onButtonClick,"onButtonClick" + Errors.CANT_NULL);
         this.onButtonClick(param1);
      }
      
      final public function as_buttonBlinking() : void
      {
         this.buttonBlinking();
      }
      
      final public function as_setStaticData(param1:Object) : void
      {
         this.setStaticData(new ModsListStaticDataVO(param1));
      }
      
      protected function buttonBlinking() : void
      {
         var _loc1_:String = "as_buttonBlinking" + Errors.ABSTRACT_INVOKE;
         DebugUtils.LOG_ERROR(_loc1_);
         throw new AbstractException(_loc1_);
      }
      
      protected function setStaticData(param1:ModsListStaticDataVO) : void
      {
         var _loc2_:String = "as_setStaticData" + Errors.ABSTRACT_INVOKE;
         DebugUtils.LOG_ERROR(_loc2_);
         throw new AbstractException(_loc2_);
      }
   }
}

