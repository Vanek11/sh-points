package me.poliroid.modsList.data
{
   import net.wg.data.constants.Errors;
   import net.wg.data.daapi.base.DAAPIDataClass;
   import net.wg.infrastructure.interfaces.entity.IDisposable;
   
   public class ModsListModsVO extends DAAPIDataClass
   {
      private static const MODSLIST_FIELD_NAME:String = "mods";
      
      public var modsList:Array = null;
      
      public function ModsListModsVO(param1:Object)
      {
         super(param1);
      }
      
      override protected function onDataWrite(param1:String, param2:Object) : Boolean
      {
         var _loc3_:Array = null;
         var _loc4_:Object = null;
         if(param1 == MODSLIST_FIELD_NAME)
         {
            _loc3_ = param2 as Array;
            App.utils.asserter.assertNotNull(_loc3_,param2 + Errors.CANT_NULL);
            this.modsList = [];
            for each(_loc4_ in _loc3_)
            {
               this.modsList.push(new ModsListItemRendererVO(_loc4_));
            }
            return false;
         }
         return super.onDataWrite(param1,param2);
      }
      
      override protected function onDispose() : void
      {
         var _loc1_:IDisposable = null;
         if(this.modsList != null)
         {
            for each(_loc1_ in this.modsList)
            {
               _loc1_.dispose();
            }
            this.modsList.splice(0,this.modsList.length);
            this.modsList = null;
         }
         super.onDispose();
      }
   }
}

