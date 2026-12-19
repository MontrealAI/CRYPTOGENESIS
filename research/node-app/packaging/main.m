// macOS launcher. No command line, helper, network service or persistent process.
#import <AppKit/AppKit.h>

int main(void) {
    @autoreleasepool {
        NSURL *page = [[NSBundle mainBundle] URLForResource:@"index" withExtension:@"html"];
        if (page && [[NSWorkspace sharedWorkspace] openURL:page]) return 0;
        [NSApplication sharedApplication];
        NSAlert *alert = [[NSAlert alloc] init];
        alert.messageText = @"SOVEREIGN Ω NODE ∞ · TEST";
        alert.informativeText = @"Cannot open the example. Check your default browser.\nImpossible d’ouvrir l’exemple. Vérifiez votre navigateur par défaut.";
        [alert runModal];
        return 1;
    }
}
