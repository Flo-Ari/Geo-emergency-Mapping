package org.geoemergency.management;
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.web.server.ResponseStatusException;
class CompatibilityTest {
    @Test void passwordMatchesPythonPbkdf2(){
        String hash="salt-fixture:"+"4f071f79ab00dd3f772d517d2297c2efa7858fe02e323b84d114c5f466834e91";
        assertEquals(hash,Accounts.password("synthetic-password-123","salt-fixture"));
        assertTrue(Accounts.verify("synthetic-password-123",hash));
        assertFalse(Accounts.verify("wrong",hash));
    }
    @Test void malformedAndOversizedPngRejected(){assertThrows(ResponseStatusException.class,()->TaskController.png("not-png"));assertThrows(ResponseStatusException.class,()->TaskController.png("data:image/png;base64,aGVsbG8="));assertThrows(ResponseStatusException.class,()->TaskController.png("x".repeat(20_000_001)));assertEquals(8,TaskController.png("data:image/png;base64,iVBORw0KGgo=").length);}
    @Test void datelineBoundsAcceptedAndInvalidNumbersRejected(){assertArrayEquals(new double[]{170,-10,-170,10},ResourceController.bounds("170,-10,-170,10"));for(String value:new String[]{"NaN,0,1,1","0,2,1,1","181,0,1,1","0,0,0,1","0,0,1"})assertThrows(ResponseStatusException.class,()->ResourceController.bounds(value));}
}
