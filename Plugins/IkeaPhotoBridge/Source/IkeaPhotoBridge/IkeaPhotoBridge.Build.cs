using UnrealBuildTool;
public class IkeaPhotoBridge : ModuleRules
{
    public IkeaPhotoBridge(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject", "Engine" });
        PrivateDependencyModuleNames.AddRange(new[] { "WebSockets", "Json" });
    }
}
