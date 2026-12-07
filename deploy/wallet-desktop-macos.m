#import <AppKit/AppKit.h>
#include <unistd.h>

static NSString *runtime(void) {
    return [NSBundle.mainBundle.bundlePath
            stringByAppendingPathComponent:@"Contents/Frameworks/python/bin/python3"];
}

static NSString *entry(void) {
    return [NSBundle.mainBundle.resourcePath stringByAppendingPathComponent:@"launch.py"];
}

static NSDictionary<NSString *, NSString *> *walletEnvironment(void) {
    NSMutableDictionary *environment = [NSProcessInfo.processInfo.environment mutableCopy];
    for (NSString *key in environment.allKeys) {
        if ([key hasPrefix:@"DYLD_"] || [key hasPrefix:@"PYTHON"] || [key hasPrefix:@"OPENSSL_"]) {
            [environment removeObjectForKey:key];
        }
    }
    return environment;
}

@interface WalletApp : NSObject <NSApplicationDelegate>
@property(nonatomic, strong) NSTask *wallet;
@end

@implementation WalletApp

- (void)showLaunchError {
    NSAlert *alert = [NSAlert new];
    alert.alertStyle = NSAlertStyleCritical;
    alert.messageText = @"SOVEREIGN Wallet";
    BOOL french = [NSLocale.preferredLanguages.firstObject hasPrefix:@"fr"];
    alert.informativeText = french
        ? @"Le portefeuille n’a pas pu s’ouvrir. Réinstallez-le depuis le disque d’installation officiel."
        : @"The wallet could not open. Reinstall it from the official disk image.";
    [NSApp activate];
    [alert runModal];
    [NSApp terminate:nil];
}

- (void)openWallet {
    NSTask *task = [NSTask new];
    task.executableURL = [NSURL fileURLWithPath:runtime()];
    task.arguments = @[@"-IB", entry(), @"--launch"];
    task.environment = walletEnvironment();
    task.standardOutput = NSFileHandle.fileHandleWithNullDevice;
    task.standardError = NSFileHandle.fileHandleWithNullDevice;
    BOOL firstLaunch = self.wallet == nil;
    __weak WalletApp *app = self;
    task.terminationHandler = ^(NSTask *finished) {
        if (finished.terminationStatus != 0) {
            dispatch_async(dispatch_get_main_queue(), ^{
                [app showLaunchError];
            });
        }
    };
    if (![task launchAndReturnError:nil]) {
        [self showLaunchError];
        return;
    }
    if (firstLaunch) self.wallet = task;
}

- (void)applicationDidFinishLaunching:(NSNotification *)notification {
    (void)notification;
    NSMenu *menu = [NSMenu new];
    NSMenuItem *item = [NSMenuItem new];
    [menu addItem:item];
    NSMenu *application = [[NSMenu alloc] initWithTitle:@"SOVEREIGN Wallet"];
    BOOL french = [NSLocale.preferredLanguages.firstObject hasPrefix:@"fr"];
    [application addItemWithTitle:french ? @"Quitter le portefeuille SOVEREIGN" : @"Quit SOVEREIGN Wallet"
                          action:@selector(terminate:) keyEquivalent:@"q"];
    item.submenu = application;
    NSApp.mainMenu = menu;
    [self openWallet];
}

- (BOOL)applicationShouldHandleReopen:(NSApplication *)sender hasVisibleWindows:(BOOL)visible {
    (void)sender;
    (void)visible;
    [self openWallet];
    return NO;
}

- (void)applicationWillTerminate:(NSNotification *)notification {
    (void)notification;
    if (self.wallet.running) [self.wallet terminate];
}
@end

int main(int argc, const char *argv[]) {
    @autoreleasepool {
        if (argc > 1) {
            NSString *python = runtime();
            NSString *script = entry();
            if (python == nil || script == nil) return 2;
            char **args = calloc((size_t)argc + 3, sizeof(char *));
            if (args == NULL) return 2;
            args[0] = (char *)python.fileSystemRepresentation;
            args[1] = "-IB";
            args[2] = (char *)script.fileSystemRepresentation;
            for (int n = 1; n < argc; ++n) args[n + 2] = (char *)argv[n];
            execv(args[0], args);
            free(args);
            return 2;
        }
        [NSApplication sharedApplication];
        [NSApp setActivationPolicy:NSApplicationActivationPolicyRegular];
        WalletApp *delegate = [WalletApp new];
        NSApp.delegate = delegate;
        [NSApp run];
        (void)delegate;
    }
    return 0;
}
