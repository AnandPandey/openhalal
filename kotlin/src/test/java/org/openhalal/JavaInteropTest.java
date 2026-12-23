package org.openhalal;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import org.junit.jupiter.api.Test;

class JavaInteropTest {
    @Test
    void javaCanCallCheckWithDefaultsAndNamedLists() {
        Result pork = OpenHalal.check("sugar, pork gelatin");
        assertEquals("haram", pork.getVerdict());
        assertEquals("pork gelatin", pork.getReasons().get(0).getFound());

        Result certified = OpenHalal.check(
            "chicken breast, salt",
            List.of("en:halal"),
            List.of(),
            List.of()
        );
        assertEquals("halal_certified", certified.getVerdict());
        assertTrue(certified.getCertified());

        Result empty = OpenHalal.check();
        assertEquals("unknown", empty.getVerdict());

        Result tagged = OpenHalal.check(
            "sugar",
            List.of(),
            List.of(),
            List.of("en:pork-gelatin")
        );
        assertEquals("haram", tagged.getVerdict());
    }

    @Test
    void javaNormalizeAndExplanation() {
        assertEquals("gelatine", OpenHalal.normalize("Gélatine"));
        Result result = OpenHalal.check("gelatin");
        assertEquals("doubtful", result.getVerdict());
        assertTrue(result.getReasons().get(0).text("fr").length() > 0);
    }
}
