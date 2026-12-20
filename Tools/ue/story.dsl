(event `NewIdentity`
 (set `self.BoutID` (`KismetGuidLibrary.Conv_GuidToString` (`KismetGuidLibrary.NewGuid`))))
(event `ContinueStory`
 (if (and (== (`self.MatchPhase`) 4) (== (`self.Deliveries`) 0))
   (bind data (`GameplayStatics.CreateSaveGameObject` :`SaveGameClass` "/Game/Combat/BP_BoutResult.BP_BoutResult_C"))
   (bind report (cast `/Game/Combat/BP_BoutResult` data))
   (set `/Game/Combat/BP_BoutResult.BoutID` (`self.BoutID`) :`self` report)
   (set `/Game/Combat/BP_BoutResult.Winner` (`self.Winner`) :`self` report)
   (set `/Game/Combat/BP_BoutResult.Method` (`self.Method`) :`self` report)
   (set `/Game/Combat/BP_BoutResult.RoundNumber` (`self.RoundNumber`) :`self` report)
   (set `/Game/Combat/BP_BoutResult.ElapsedTicks` (`self.FightTick`) :`self` report)
   (set `/Game/Combat/BP_BoutResult.RedPoints` (`self.RedPoints`) :`self` report)
   (set `/Game/Combat/BP_BoutResult.WhitePoints` (`self.WhitePoints`) :`self` report)
   (bind saved (`GameplayStatics.SaveGameToSlot` report (`self.ResultSlot`) 0))
   (if saved
     (set `self.Deliveries` 1)
     (set `self.MatchPhase` 5)
     (if (`KismetStringLibrary.StartsWith` (`self.ResultSlot`) "XOX_Bout_") (`self.ReturnToReader`))
     (else (`KismetSystemLibrary.PrintString` :`InString` "Result save failed. Press Enter to retry.")))))
