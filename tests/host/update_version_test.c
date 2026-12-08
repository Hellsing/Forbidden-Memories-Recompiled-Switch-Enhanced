/* The version parser and order: vX.Y.Z.N carries the Switch release counter,
 * and a fourth component must not make the tag unreadable. */

#include "pc/platform/update.h"

#include <assert.h>
#include <string.h>

static UpdateVersion parsed(const char *text)
{
    UpdateVersion version;
    assert(Update_ParseVersion(text, &version));
    return version;
}

int main(void)
{
    UpdateVersion a, b;

    a = parsed("v0.3.1.1");
    assert(a.major == 0 && a.minor == 3 && a.patch == 1 && a.revision == 1);
    assert(a.pre[0] == '\0');

    a = parsed("v0.3.1.1-beta");
    assert(a.revision == 1 && strcmp(a.pre, "beta") == 0);

    a = parsed("v0.3.1");
    assert(a.revision == 0);

    /* The fourth component is a number, not a free suffix. */
    assert(!Update_ParseVersion("v0.3.1.1.2", &a));
    assert(!Update_ParseVersion("v0.3.1.01", &a));
    assert(!Update_ParseVersion("v0.3.1.", &a));

    a = parsed("v0.3.1.1");
    b = parsed("v0.3.1.2");
    assert(Update_CompareVersions(&a, &b) < 0);

    a = parsed("v0.3.1.9");
    b = parsed("v0.3.2");
    assert(Update_CompareVersions(&a, &b) < 0);

    a = parsed("v0.3.1.1-beta");
    b = parsed("v0.3.1.1");
    assert(Update_CompareVersions(&a, &b) < 0);

    a = parsed("v0.3.1.2");
    b = parsed("v0.3.1.2");
    assert(Update_CompareVersions(&a, &b) == 0);
    return 0;
}
